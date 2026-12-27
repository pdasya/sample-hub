"""One cell of the matrix. All samples are invented."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.app.add_invented_series import PASSWORD as INVENTED_PASSWORD
from sample_hub_api.app.add_invented_series import InventedSeries, add_invented_series
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.samples import GroupAccess, Sample, Series
from sample_hub_api.shared.db.steps import DoneOn, SeriesStep, StepType
from tests.factories import (
    PASSWORD,
    make_account_with_password,
    make_attempt,
    make_sample,
    make_series,
    make_series_member,
    make_shared_workspace,
    make_step,
)


async def sign_in(client: AsyncClient, account: Account, password: str = PASSWORD) -> None:
    answer = await client.post("/api/session", json={"email": account.email, "password": password})
    assert answer.is_success


async def load(client: AsyncClient, series: Series, sample_id: UUID, step_id: UUID) -> Response:
    return await client.get(
        f"/api/workspaces/{series.workspace_id}/series/{series.id}"
        f"/samples/{sample_id}/steps/{step_id}"
    )


async def open_invented_series(client: AsyncClient, session: AsyncSession) -> InventedSeries:
    invented = await add_invented_series(session)
    await sign_in(client, invented.owner, INVENTED_PASSWORD)
    return invented


async def load_invented(
    client: AsyncClient, session: AsyncSession, series: Series, label: str, code: str
) -> dict[str, Any]:
    sample_id = (
        await session.scalars(
            select(Sample.id).where(Sample.series_id == series.id, Sample.label == label)
        )
    ).one()
    step_id = (
        await session.scalars(
            select(SeriesStep.id)
            .join(StepType, StepType.id == SeriesStep.step_type_id)
            .where(SeriesStep.series_id == series.id, StepType.code == code)
        )
    ).one()
    answer = await load(client, series, sample_id, step_id)
    assert answer.status_code == 200, answer.json()
    cell: dict[str, Any] = answer.json()
    return cell


def outline(cell: dict[str, Any]) -> list[tuple[str, str | None, bool, list[tuple[str, bool]]]]:
    """Of each piece: the end of its label, its status, whether it decides, and its attempts."""
    return [
        (
            piece["label"].removeprefix("INVENTED-"),
            piece["status"],
            piece["decides_status"],
            [(attempt["state"], attempt["is_in_history"]) for attempt in piece["attempts"]],
        )
        for piece in cell["pieces"]
    ]


async def test_cell_names_the_piece_that_gave_the_status(
    client: AsyncClient, session: AsyncSession
) -> None:
    crystals = (await open_invented_series(client, session)).crystals

    # One crystal is to be measured again, but another is measured.
    done = await load_invented(client, session, crystals, "INVENTED-033", "seebeck_resistivity")
    # The Redo of one crystal wins over the measurement of another that is in progress.
    redo = await load_invented(client, session, crystals, "INVENTED-034", "seebeck_resistivity")
    # The repeat has begun, so the Redo before it does not count.
    repeated = await load_invented(client, session, crystals, "INVENTED-035", "seebeck_resistivity")

    assert done["status"] == "done"
    assert outline(done) == [
        ("033-C1", "redo", False, [("redo", False)]),
        ("033-C2", "done", True, [("done", False)]),
    ]
    assert redo["status"] == "redo"
    assert outline(redo)[:2] == [
        ("034-C1", "redo", True, [("redo", False)]),
        ("034-C2", "in_progress", False, [("in_progress", False)]),
    ]
    assert repeated["status"] == "in_progress"
    assert outline(repeated)[0] == (
        "035-C1",
        "in_progress",
        True,
        [("in_progress", False), ("redo", False)],
    )
    assert all(piece[1:3] == ("to_do", False) for piece in outline(repeated)[1:])
    assert done["attempts"] == redo["attempts"] == []


async def test_attempt_says_who_did_it_and_who_confirmed_it(
    client: AsyncClient, session: AsyncSession
) -> None:
    invented = await open_invented_series(client, session)

    cell = await load_invented(
        client, session, invented.crystals, "INVENTED-006", "seebeck_resistivity"
    )

    (attempt,) = cell["pieces"][0]["attempts"]
    assert UUID(attempt.pop("id"))
    # In batch 2 the samples are worked on from 8 September, 5 days after 2 + 1 September. The two
    # crystals are annealed first, one a day. Everything is confirmed 6 hours after it began.
    assert attempt == {
        "state": "done",
        "redo_reason": None,
        "is_main": True,
        "is_in_history": False,
        "performed_by": "Invented Colleague",
        "started_at": "2026-09-10T08:00:00Z",
        "confirmed_by": "Invented Person",
        "confirmed_at": "2026-09-10T14:00:00Z",
    }


async def test_history_is_shown_but_decides_nothing(
    client: AsyncClient, session: AsyncSession
) -> None:
    invented = await open_invented_series(client, session)

    to_do = await load_invented(
        client, session, invented.crystals, "INVENTED-036", "seebeck_resistivity"
    )
    sintered = await load_invented(client, session, invented.sintered, "INVENTED-SPS-02", "density")
    # The old bar was never measured at this step, but its pellet was replaced.
    hall = await load_invented(client, session, invented.sintered, "INVENTED-SPS-02", "hall")

    assert (to_do["status"], to_do["waits_for"]) == ("to_do", [])
    assert outline(to_do)[0] == ("036-C1", "to_do", False, [("done", True)])
    assert outline(sintered) == [
        ("SPS-02-T1", None, False, [("done", True)]),
        ("SPS-02-T2", "done", True, [("done", False)]),
    ]
    assert outline(hall) == [("SPS-02-T1-B1", None, False, [])]


async def test_bar_names_its_pellet(client: AsyncClient, session: AsyncSession) -> None:
    sintered = (await open_invented_series(client, session)).sintered

    cell = await load_invented(client, session, sintered, "INVENTED-SPS-01", "seebeck_resistivity")

    assert [(piece["label"], piece["cut_from"]) for piece in cell["pieces"]] == [
        ("INVENTED-SPS-01-T1-B1", "INVENTED-SPS-01-T1")
    ]


async def test_step_on_the_synthesis_is_the_same_for_all_its_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    crystals = (await open_invented_series(client, session)).crystals

    first = await load_invented(client, session, crystals, "INVENTED-051", "xrd")
    last = await load_invented(client, session, crystals, "INVENTED-055", "xrd")

    assert first == last
    assert first["synthesis"] == {"label": "INVENTED-SYN-11", "sample_count": 5}
    assert (first["status"], first["pieces"]) == ("done", [])
    assert [(attempt["state"], attempt["redo_reason"]) for attempt in first["attempts"]] == [
        ("done", None),
        ("redo", "Invented: the sample holder was tilted"),
    ]


async def test_skipped_and_waiting_cells(client: AsyncClient, session: AsyncSession) -> None:
    crystals = (await open_invented_series(client, session)).crystals

    skipped = await load_invented(client, session, crystals, "INVENTED-066", "xrd")
    waiting = await load_invented(client, session, crystals, "INVENTED-076", "annealing")

    assert (skipped["status"], skipped["waits_for"]) == ("skipped", None)
    assert len(waiting["waits_for"]) == 1
    assert waiting["pieces"] == []


async def test_step_on_the_whole_sample_has_its_attempts(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    series = await make_series(session, workspace, owner)
    await sign_in(client, owner)
    step = await make_step(session, series, done_on=DoneOn.SAMPLE)
    sample, other = [await make_sample(session, series) for _ in range(2)]
    attempt = await make_attempt(session, step, sample)
    await make_attempt(session, step, other)

    cell = (await load(client, series, sample.id, step.id)).json()

    assert cell["status"] == "in_progress"
    assert (cell["synthesis"], cell["pieces"]) == (None, [])
    # Nobody is named, as after an import.
    assert [(row["id"], row["performed_by"], row["started_at"]) for row in cell["attempts"]] == [
        (str(attempt.id), None, None)
    ]


async def test_cell_that_the_matrix_does_not_have_is_not_found(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    series, other = [await make_series(session, workspace, owner) for _ in range(2)]
    await sign_in(client, owner)
    sample, step = await make_sample(session, series), await make_step(session, series)
    hidden = await make_step(session, series, is_hidden=True)
    sample_of_other = await make_sample(session, other)
    step_of_other = await make_step(session, other)

    answers = [
        await load(client, series, sample_id, step_id)
        for sample_id, step_id in [
            (sample.id, step.id),
            (sample.id, hidden.id),
            (sample.id, step_of_other.id),
            (sample_of_other.id, step.id),
            (sample_of_other.id, step_of_other.id),
            (uuid4(), step.id),
        ]
    ]

    assert [answer.status_code for answer in answers] == [200, 404, 404, 404, 404, 404]


async def test_cell_needs_a_signed_in_person(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    series = await make_series(session, workspace, owner)
    sample, step = await make_sample(session, series), await make_step(session, series)

    answer = await load(client, series, sample.id, step.id)

    assert (answer.status_code, answer.json()["code"]) == (401, "not_signed_in")


@pytest.mark.parametrize("role", Role)
async def test_cell_of_a_closed_series_does_not_seem_to_exist(
    client: AsyncClient, session: AsyncSession, role: Role
) -> None:
    person = await make_account_with_password(session)
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {person: role, owner: Role.OWNER})
    series = await make_series(session, workspace, owner, group_access=GroupAccess.NONE)
    sample, step = await make_sample(session, series), await make_step(session, series)
    await sign_in(client, person)

    closed = await load(client, series, sample.id, step.id)
    await make_series_member(session, series, person, Role.VIEWER)
    as_viewer = await load(client, series, sample.id, step.id)

    assert (closed.status_code, closed.json()["code"]) == (404, "not_found")
    assert as_viewer.status_code == 200
