import asyncio
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.series import service
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import (
    make_account,
    make_parameter,
    make_sample,
    make_series,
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

    async def add(unit: str) -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await service.add_parameter(
                    session,
                    person.id,
                    series.workspace_id,
                    series.id,
                    name="T",
                    unit=unit,
                    version=1,
                )
            except service.EditConflictError:
                return "conflict"
        return "added"

    results = await asyncio.gather(add("K"), add("°C"))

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
                with_values=False,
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
