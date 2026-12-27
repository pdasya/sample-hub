import asyncio
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.series import access, samples, service
from sample_hub_api.domains.workspaces import service as workspaces
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import (
    GroupAccess,
    Sample,
    SampleParameterValue,
    Series,
    SeriesMember,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import (
    make_account,
    make_parameter,
    make_sample,
    make_series,
    make_series_member,
    make_shared_workspace,
)


@pytest.fixture
async def engine(database_url: URL, owner_url: URL) -> AsyncIterator[AsyncEngine]:
    """For people with a connection each. Their rows are committed, and removed afterwards."""
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    yield engine
    # The API may delete neither events nor series.
    owner_engine = create_async_engine(owner_url, poolclass=NullPool, hide_parameters=True)
    async with AsyncSession(owner_engine) as session:
        for table in (
            Event,
            SampleParameterValue,
            Sample,
            SeriesParameter,
            SeriesMember,
            Series,
            WorkspaceMember,
            Workspace,
            Account,
        ):
            await session.execute(delete(table))
        await session.commit()
    await owner_engine.dispose()
    await engine.dispose()


async def make_person_with_series(session: AsyncSession) -> tuple[Account, Series]:
    person = await make_account(session)
    workspace = await make_shared_workspace(session, {person: Role.OWNER})
    return person, await make_series(session, workspace, person)


async def test_only_one_of_two_simultaneous_changes_is_saved(engine: AsyncEngine) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        person, series = await make_person_with_series(session)
        await session.commit()

    async def add(name: str) -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await service.add_parameter(
                    session,
                    person.id,
                    series.workspace_id,
                    series.id,
                    service.NewParameter(name, "number", "1"),
                    version=1,
                )
            except service.EditConflictError:
                return "conflict"
        return "added"

    results = await asyncio.gather(add("x"), add("y"))

    assert sorted(results) == ["added", "conflict"]


async def test_removing_a_parameter_waits_for_a_value_that_is_being_added(
    engine: AsyncEngine,
) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        person, series = await make_person_with_series(session)
        parameter = await make_parameter(session, series)
        await session.commit()

    async def remove() -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await service.remove_parameter(
                session,
                person.id,
                series.workspace_id,
                series.id,
                parameter.id,
                version=1,
                value_count=0,
            )

    async with AsyncSession(engine, expire_on_commit=False) as adding:
        await make_sample(adding, series, {parameter: Decimal("0.1")})
        removal = asyncio.create_task(remove())
        done, _ = await asyncio.wait({removal}, timeout=0.5)
        await adding.commit()

    assert not done
    with pytest.raises(service.ParameterHasValuesError):
        await removal
    async with AsyncSession(engine) as session:
        assert (await session.scalars(select(SampleParameterValue.value))).all() == [Decimal("0.1")]


async def test_closing_a_series_stops_a_change_that_waits_for_it(engine: AsyncEngine) -> None:
    """The person could edit the series when the request was checked."""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        owner, series = await make_person_with_series(session)
        series.group_access = GroupAccess.EDIT
        editor = await make_account(session)
        session.add(
            WorkspaceMember(
                workspace_id=series.workspace_id, account_id=editor.id, role=Role.EDITOR
            )
        )
        await session.commit()

    async def add_parameter() -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await service.add_parameter(
                session,
                editor.id,
                series.workspace_id,
                series.id,
                service.NewParameter("x", "number", "1"),
                version=series.version,
            )

    async with AsyncSession(engine, expire_on_commit=False) as closing:
        locked = await service.lock_series(
            closing, owner.id, series.workspace_id, series.id, series.version
        )
        change = asyncio.create_task(add_parameter())
        done, _ = await asyncio.wait({change}, timeout=0.5)
        locked.group_access = GroupAccess.NONE
        await closing.commit()

    assert not done
    with pytest.raises(service.SeriesNotFoundError):
        await change


async def test_nobody_gets_a_role_while_leaving_the_workspace(engine: AsyncEngine) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        owner, series = await make_person_with_series(session)
        other_series = await make_series(
            session, await session.get_one(Workspace, series.workspace_id), owner
        )
        leaving = await make_account(session)
        session.add(
            WorkspaceMember(
                workspace_id=series.workspace_id, account_id=leaving.id, role=Role.VIEWER
            )
        )
        await session.flush()
        await make_series_member(session, other_series, leaving, Role.EDITOR)
        await session.commit()

    async def give(target: Series) -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await access.set_role(
                    session,
                    owner.id,
                    series.workspace_id,
                    target.id,
                    leaving.id,
                    role=Role.VIEWER,
                    previous_role=None if target is series else Role.EDITOR,
                )
            except access.MemberNotFoundError:
                return "no member"
        return "given"

    async def remove() -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await workspaces.remove_member(session, owner.id, series.workspace_id, leaving.id)
        return "removed"

    results = await asyncio.gather(give(series), remove(), give(other_series))

    assert results[1] == "removed"
    assert {results[0], results[2]} <= {"given", "no member"}
    async with AsyncSession(engine) as session:
        assert (await session.scalars(select(SeriesMember))).all() == []


async def test_only_one_of_two_series_gets_the_same_ids_at_once(engine: AsyncEngine) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        person, series = await make_person_with_series(session)
        workspace = await session.get_one(Workspace, series.workspace_id)
        other_series = await make_series(session, workspace, person)
        await session.commit()

    async def create(target: Series) -> list[str]:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            created = await samples.create_samples(
                session,
                person.id,
                workspace.id,
                target.id,
                parameters=[],
                left_out=set(),
                label_pattern=samples.LabelPattern("INV-", 3, ""),
                first_number=1,
                copy_from_sample_id=None,
                version=1,
            )
        return [sample.label for sample in created]

    results = await asyncio.gather(create(series), create(other_series), return_exceptions=True)

    (refused,) = [result for result in results if isinstance(result, samples.LabelsTakenError)]
    assert refused.labels == ["INV-001"]
    assert ["INV-001"] in results
    async with AsyncSession(engine) as session:
        assert (await session.scalars(select(Sample.label))).all() == ["INV-001"]


async def test_a_series_is_not_created_without_its_samples(engine: AsyncEngine) -> None:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        person, series = await make_person_with_series(session)
        await make_sample(session, series, label="INV-001")
        await session.commit()

    async with AsyncSession(engine) as session:
        with pytest.raises(samples.LabelsTakenError):
            await samples.create_series(
                session,
                person.id,
                series.workspace_id,
                service.NewSeries(name="Invented", formula=None, parameters=[], steps=[]),
                samples.FirstSamples(
                    values=[],
                    left_out=set(),
                    label_pattern=samples.LabelPattern("INV-", 3, ""),
                    first_number=1,
                ),
            )

    async with AsyncSession(engine) as session:
        assert (await session.scalars(select(Series.id))).all() == [series.id]
        assert (await session.scalars(select(Event))).all() == []
