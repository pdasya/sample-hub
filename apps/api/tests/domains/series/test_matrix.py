"""The matrix of a series. All samples are invented."""

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import delete, select
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.app.add_invented_series import PASSWORD as INVENTED_PASSWORD
from sample_hub_api.app.add_invented_series import InventedSeries, add_invented_series
from sample_hub_api.domains.series import matrix as series_matrix
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.attempts import AttemptState
from sample_hub_api.shared.db.samples import (
    GroupAccess,
    Sample,
    SampleParameterValue,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.steps import SkippedStep, StepRequirement
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.progress.series import find_progress
from tests.factories import (
    PASSWORD,
    make_account_with_password,
    make_attempt,
    make_parameter,
    make_sample,
    make_series,
    make_series_member,
    make_shared_workspace,
    make_step,
    make_synthesis,
)


async def sign_in(client: AsyncClient, account: Account, password: str = PASSWORD) -> None:
    answer = await client.post("/api/session", json={"email": account.email, "password": password})
    assert answer.is_success


async def load(client: AsyncClient, series: Series) -> Response:
    return await client.get(f"/api/workspaces/{series.workspace_id}/series/{series.id}/matrix")


async def make_open_series(client: AsyncClient, session: AsyncSession) -> Series:
    """A series of a person who is signed in."""
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    await sign_in(client, owner)
    return await make_series(session, workspace, owner)


async def open_invented_series(client: AsyncClient, session: AsyncSession) -> InventedSeries:
    invented = await add_invented_series(session)
    await sign_in(client, invented.owner, INVENTED_PASSWORD)
    return invented


async def test_matrix_has_every_sample_with_its_values_and_every_step(
    client: AsyncClient, session: AsyncSession
) -> None:
    series = await make_open_series(client, session)
    x = await make_parameter(session, series, name="x")
    y = await make_parameter(session, series, name="y")
    weighing = await make_step(session, series, "weighing", position=0)
    synthesis = await make_step(session, series, "synthesis", position=1)
    annealing = await make_step(session, series, "annealing", position=2)
    hidden = await make_step(session, series, "sem_edx", position=3, is_hidden=True)
    session.add_all(
        StepRequirement(series_id=series.id, step_id=step.id, required_step_id=required.id)
        for step, required in [(synthesis, weighing), (annealing, synthesis)]
    )
    batch = await make_synthesis(session, series)
    first = await make_sample(
        session,
        series,
        {x: Decimal("0.10"), y: Decimal("2")},
        synthesis_id=batch.id,
        composition="Na0.9K0.1Cl",
    )
    skipping = await make_sample(session, series, {y: Decimal("3")}, synthesis_id=batch.id)
    dropped = await make_sample(
        session, series, synthesis_id=batch.id, drop_reason="Invented: the ampoule broke"
    )
    await make_attempt(
        session,
        weighing,
        batch,
        state=AttemptState.DONE,
        confirmed_by_id=series.owner_id,
        confirmed_at=datetime(2026, 9, 1, tzinfo=UTC),
    )
    session.add(
        SkippedStep(series_id=series.id, sample_id=skipping.id, series_step_id=annealing.id)
    )
    await session.flush()

    answer = await load(client, series)

    assert answer.status_code == 200, answer.json()
    matrix = answer.json()
    done = {"status": "done", "waits_for": None}
    assert matrix["samples"] == [
        {
            "id": str(first.id),
            "label": first.label,
            "composition": "Na0.9K0.1Cl",
            "drop_reason": None,
            "values": [
                {"parameter_id": str(x.id), "value": "0.10"},
                {"parameter_id": str(y.id), "value": "2"},
            ],
            "completion": {"done": 1, "total": 3, "percent": 33},
            "cells": [
                done,
                {"status": "to_do", "waits_for": []},
                {"status": "to_do", "waits_for": [str(synthesis.id)]},
            ],
        },
        {
            "id": str(skipping.id),
            "label": skipping.label,
            "composition": None,
            "drop_reason": None,
            "values": [{"parameter_id": str(y.id), "value": "3"}],
            "completion": {"done": 1, "total": 2, "percent": 50},
            "cells": [
                done,
                {"status": "to_do", "waits_for": []},
                {"status": "skipped", "waits_for": None},
            ],
        },
        {
            "id": str(dropped.id),
            "label": dropped.label,
            "composition": None,
            "drop_reason": "Invented: the ampoule broke",
            "values": [],
            "completion": None,
            "cells": [done, *[{"status": "to_do", "waits_for": None}] * 2],
        },
    ]
    assert matrix["steps"] == [
        {"id": str(weighing.id), "completion": {"done": 2, "total": 2, "percent": 100}},
        {"id": str(synthesis.id), "completion": {"done": 0, "total": 2, "percent": 0}},
        {"id": str(annealing.id), "completion": {"done": 0, "total": 1, "percent": 0}},
    ]
    assert matrix["completion"] == {"done": 2, "total": 5, "percent": 40}
    assert [step["id"] for step in matrix["series"]["steps"]] == [
        str(step.id) for step in (weighing, synthesis, annealing, hidden)
    ]


async def test_matrix_shows_the_numbers_of_the_calculation(
    client: AsyncClient, session: AsyncSession
) -> None:
    """Those of the invented series are worked out by hand in tests/shared/progress."""
    invented = await open_invented_series(client, session)

    for series in (invented.crystals, invented.sintered):
        matrix = (await load(client, series)).json()
        progress = (
            await find_progress(session, select(Sample.id).where(Sample.series_id == series.id))
        )[series.id]

        assert matrix["completion"] == {
            **progress.completion._asdict(),
            "percent": progress.completion.percent,
        }
        step_ids = [UUID(step["id"]) for step in matrix["steps"]]
        assert set(step_ids) == progress.steps.keys()
        for sample in matrix["samples"]:
            statuses = progress.statuses[UUID(sample["id"])]
            assert [cell["status"] for cell in sample["cells"]] == [
                statuses[step_id] for step_id in step_ids
            ]


async def test_matrix_of_the_invented_crystals(client: AsyncClient, session: AsyncSession) -> None:
    invented = await open_invented_series(client, session)

    matrix = (await load(client, invented.crystals)).json()

    # Worked out by hand in tests/shared/progress/test_series.py.
    assert matrix["completion"] == {"done": 239, "total": 387, "percent": 62}
    assert len(matrix["samples"]) == 100
    assert sum(sample["completion"] is None for sample in matrix["samples"]) == 3
    # Weighing can be done now for 14 samples.
    assert Counter(sample["cells"][0]["waits_for"] == [] for sample in matrix["samples"]) == {
        True: 14,
        False: 86,
    }


async def test_series_without_samples_has_no_percentages(
    client: AsyncClient, session: AsyncSession
) -> None:
    series = await make_open_series(client, session)
    step = await make_step(session, series)
    await make_step(session, series, "sem_edx", is_hidden=True)

    matrix = (await load(client, series)).json()

    nothing = {"done": 0, "total": 0, "percent": None}
    assert matrix["samples"] == []
    assert matrix["completion"] == nothing
    assert matrix["steps"] == [{"id": str(step.id), "completion": nothing}]


async def test_series_without_steps_still_shows_its_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    series = await make_open_series(client, session)
    sample = await make_sample(session, series)
    # In the same workspace, but not in this series.
    owner = await session.get_one(Account, series.owner_id)
    workspace = await session.get_one(Workspace, series.workspace_id)
    other = await make_series(session, workspace, owner)
    await make_sample(session, other)

    matrix = (await load(client, series)).json()

    assert matrix["steps"] == []
    assert [(row["id"], row["cells"]) for row in matrix["samples"]] == [(str(sample.id), [])]


async def test_matrix_needs_a_signed_in_person(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})

    answer = await load(client, await make_series(session, workspace, owner))

    assert (answer.status_code, answer.json()["code"]) == (401, "not_signed_in")


@pytest.mark.parametrize("role", Role)
async def test_matrix_of_a_closed_series_does_not_seem_to_exist(
    client: AsyncClient, session: AsyncSession, role: Role
) -> None:
    person = await make_account_with_password(session)
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {person: role, owner: Role.OWNER})
    series = await make_series(session, workspace, owner, group_access=GroupAccess.NONE)
    await sign_in(client, person)

    closed = await load(client, series)
    unknown = await client.get(f"/api/workspaces/{workspace.id}/series/{uuid4()}/matrix")
    await make_series_member(session, series, person, Role.VIEWER)
    as_viewer = await load(client, series)

    assert (closed.status_code, closed.json()) == (404, unknown.json())
    assert (as_viewer.status_code, as_viewer.json()["series"]["can_edit"]) == (200, False)


async def test_long_series_takes_as_many_statements_as_a_short_one(
    client: AsyncClient, session: AsyncSession
) -> None:
    invented = await open_invented_series(client, session)
    connection = (await session.connection()).sync_connection
    assert connection is not None
    statements: list[Any] = []
    sqlalchemy_event.listen(
        connection, "before_cursor_execute", lambda *arguments: statements.append(arguments[2])
    )

    async def count_statements(series: Series, sample_count: int) -> int:
        statements.clear()
        assert len((await load(client, series)).json()["samples"]) == sample_count
        return len(statements)

    # 9 steps of 8 samples, and 5 steps of 100.
    short = await count_statements(invented.sintered, 8)
    assert short == await count_statements(invented.crystals, 100) > 0


async def test_sample_added_meanwhile_is_not_counted(
    client: AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    series = await make_open_series(client, session)
    await make_step(session, series)
    sample = await make_sample(session, series)

    async def add_sample_first(*arguments: Any) -> Any:
        await make_sample(session, series)
        return await find_progress(*arguments)

    monkeypatch.setattr(series_matrix, "find_progress", add_sample_first)
    matrix = (await load(client, series)).json()

    assert [row["id"] for row in matrix["samples"]] == [str(sample.id)]
    assert matrix["completion"]["total"] == matrix["steps"][0]["completion"]["total"] == 1


async def test_parameter_removed_meanwhile_does_not_look_empty(
    client: AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    series = await make_open_series(client, session)
    x = await make_parameter(session, series)
    await make_sample(session, series, {x: Decimal("0.1")})
    load_values = series_matrix._load_values

    async def remove_parameter_first(*arguments: Any) -> Any:
        await session.execute(
            delete(SampleParameterValue).where(SampleParameterValue.parameter_id == x.id)
        )
        await session.execute(delete(SeriesParameter).where(SeriesParameter.id == x.id))
        return await load_values(*arguments)

    monkeypatch.setattr(series_matrix, "_load_values", remove_parameter_first)
    matrix = (await load(client, series)).json()

    assert matrix["series"]["parameters"] == []
    assert matrix["samples"][0]["values"] == []
