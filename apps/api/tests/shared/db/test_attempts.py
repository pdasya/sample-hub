"""The rules of attempts that the database keeps. All samples are invented."""

from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.attempts import Attempt, AttemptState
from sample_hub_api.shared.db.pieces import Piece, PieceKind
from sample_hub_api.shared.db.samples import Sample, Series, Synthesis
from sample_hub_api.shared.db.steps import DoneOn
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    make_account,
    make_attempt,
    make_personal_workspace,
    make_piece,
    make_sample,
    make_series,
    make_step,
    make_synthesis,
)

REDO = {"state": AttemptState.REDO, "redo_reason": "Invented reason"}


@pytest.fixture
async def owner(session: AsyncSession) -> Account:
    return await make_account(session)


@pytest.fixture
async def workspace(session: AsyncSession, owner: Account) -> Workspace:
    return await make_personal_workspace(session, owner)


@pytest.fixture
async def series(session: AsyncSession, workspace: Workspace, owner: Account) -> Series:
    return await make_series(session, workspace, owner)


@pytest.fixture
async def sample(session: AsyncSession, series: Series) -> Sample:
    return await make_sample(session, series)


async def test_step_has_several_attempts_on_different_pieces(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    first, second = [await make_piece(session, sample) for _ in range(2)]

    await make_attempt(session, step, first, **REDO)
    await make_attempt(session, step, first)
    await make_attempt(session, step, second)

    pieces = select(Attempt.piece_id, Attempt.state).order_by(Attempt.id)
    assert [tuple(row) for row in await session.execute(pieces)] == [
        (first.id, "redo"),
        (first.id, "in_progress"),
        (second.id, "in_progress"),
    ]


async def test_hidden_step_keeps_its_attempts(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    attempt = await make_attempt(session, step, await make_piece(session, sample), is_main=True)

    step.is_hidden = True
    await session.flush()

    kept = select(Attempt.id, Attempt.is_main).where(Attempt.series_step_id == step.id)
    assert (await session.execute(kept)).one() == (attempt.id, True)
    with pytest.raises(IntegrityError, match="attempts_series_step_id_series_id_done_on_fkey"):
        await session.delete(step)
        await session.flush()


async def test_samples_of_a_shared_synthesis_read_one_attempt(
    session: AsyncSession, series: Series
) -> None:
    synthesis = await make_synthesis(session, series)
    for _ in range(5):
        await make_sample(session, series, synthesis_id=synthesis.id)
    weighing = await make_step(session, series, "weighing")

    await make_attempt(session, weighing, synthesis)

    assert await session.scalar(select(func.count(Attempt.id))) == 1
    seen = select(func.count()).join_from(
        Sample, Attempt, Attempt.synthesis_id == Sample.synthesis_id
    )
    assert await session.scalar(seen) == 5


async def test_attempt_names_what_its_step_is_done_on(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    subjects: dict[DoneOn, Synthesis | Sample | Piece] = {
        DoneOn.SYNTHESIS: await make_synthesis(session, series),
        DoneOn.SAMPLE: sample,
        DoneOn.CRYSTAL: await make_piece(session, sample),
    }
    for done_on in subjects:
        step = await make_step(session, series, done_on=done_on)
        for given, subject in subjects.items():
            if given == done_on:
                await make_attempt(session, step, subject)
                continue
            with pytest.raises(IntegrityError, match="attempts_done_on_check"):
                async with session.begin_nested():
                    await make_attempt(session, step, subject)


async def test_piece_has_the_kind_of_the_step(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    powder = await make_piece(session, sample, kind=PieceKind.POWDER)

    with pytest.raises(IntegrityError, match="attempts_piece_id_sample_id_done_on_fkey"):
        async with session.begin_nested():
            await make_attempt(session, step, powder)
    # Naming the kind of the piece instead of the one of the step does not help.
    with pytest.raises(IntegrityError, match="attempts_series_step_id_series_id_done_on_fkey"):
        await make_attempt(session, step, powder, done_on=DoneOn.POWDER)


async def test_attempt_stays_within_a_series(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series, sample: Sample
) -> None:
    another_series = await make_series(session, workspace, owner)
    crystal = await make_piece(session, sample)
    synthesis = await make_synthesis(session, series)

    on_crystal = await make_step(session, another_series)
    with pytest.raises(IntegrityError, match="attempts_sample_id_series_id_fkey"):
        async with session.begin_nested():
            await make_attempt(session, on_crystal, crystal)
    on_synthesis = await make_step(session, another_series, "weighing")
    with pytest.raises(IntegrityError, match="attempts_synthesis_id_series_id_fkey"):
        await make_attempt(session, on_synthesis, synthesis)


async def test_what_attempts_were_done_on_does_not_change(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    crystal = await make_piece(session, sample)
    await make_attempt(session, step, crystal)

    for changed, field in ((step, "done_on"), (crystal, "kind")):
        with pytest.raises(IntegrityError, match="attempts_series_step_id_series_id_done_on_fkey"):
            async with session.begin_nested():
                setattr(changed, field, "powder")


async def test_attempts_move_with_their_crystal(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    crystal = await make_piece(session, sample)
    attempt = await make_attempt(session, step, crystal, is_main=True)
    new_sample = await make_sample(session, series)

    crystal.sample_id = new_sample.id
    await session.flush()

    await session.refresh(attempt)
    assert (attempt.sample_id, attempt.is_main) == (new_sample.id, True)


async def test_crystal_does_not_bring_a_second_main_attempt(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    crystal = await make_piece(session, sample)
    new_sample = await make_sample(session, series)
    await make_attempt(session, step, crystal, is_main=True)
    await make_attempt(session, step, await make_piece(session, new_sample), is_main=True)

    crystal.sample_id = new_sample.id
    with pytest.raises(IntegrityError, match="attempts_main_of_sample_key"):
        await session.flush()


async def test_sample_has_one_main_attempt_of_a_step_across_its_pieces(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series)
    first, second = [await make_piece(session, sample) for _ in range(2)]
    await make_attempt(session, step, first, is_main=True)
    await make_attempt(session, step, second)
    await make_attempt(session, await make_step(session, series), first, is_main=True)

    with pytest.raises(IntegrityError, match="attempts_main_of_sample_key"):
        await make_attempt(session, step, second, is_main=True)


async def test_synthesis_has_one_main_attempt_of_a_step(
    session: AsyncSession, series: Series
) -> None:
    step = await make_step(session, series, "xrd")
    synthesis = await make_synthesis(session, series)
    await make_attempt(session, step, synthesis, is_main=True)
    await make_attempt(session, step, await make_synthesis(session, series), is_main=True)

    with pytest.raises(IntegrityError, match="attempts_main_of_synthesis_key"):
        await make_attempt(session, step, synthesis, is_main=True)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"state": "todo"}, "state"),
        ({"state": AttemptState.REDO}, "redo_reason"),
        ({"redo_reason": "Invented reason"}, "redo_reason"),
        ({**REDO, "redo_reason": " \n"}, "redo_reason_text"),
        ({**REDO, "redo_reason": "a" * 2001}, "redo_reason_text"),
        ({**REDO, "is_main": True}, "main_not_redo"),
        ({"state": AttemptState.DONE}, "confirmed"),
        ({"state": AttemptState.DONE, "confirmed_at": func.now()}, "confirmed"),
        ({"confirmed_at": func.now()}, "confirmed"),
        ({**REDO, "confirmed_at": func.now()}, "confirmed"),
    ],
)
async def test_database_refuses_a_wrong_attempt(
    session: AsyncSession,
    series: Series,
    sample: Sample,
    values: dict[str, Any],
    constraint: str,
) -> None:
    step = await make_step(session, series, done_on=DoneOn.SAMPLE)

    with pytest.raises(IntegrityError, match=f"attempts_{constraint}_check"):
        await make_attempt(session, step, sample, **values)


async def test_api_can_confirm_an_attempt_and_send_it_to_redo(
    session: AsyncSession, owner: Account, series: Series, sample: Sample
) -> None:
    attempt = await make_attempt(
        session, await make_step(session, series, done_on=DoneOn.SAMPLE), sample
    )

    attempt.performed_by_id, attempt.started_at = owner.id, func.now()
    attempt.state, attempt.is_main = AttemptState.DONE, True
    attempt.confirmed_by_id, attempt.confirmed_at = owner.id, func.now()
    await session.flush()
    attempt.state, attempt.redo_reason = AttemptState.REDO, "Invented reason"
    attempt.is_main, attempt.is_in_history = False, True
    await session.flush()

    assert (attempt.version, attempt.confirmed_by_id) == (3, owner.id)


async def test_attempt_in_progress_is_not_confirmed(
    session: AsyncSession, owner: Account, series: Series, sample: Sample
) -> None:
    step = await make_step(session, series, done_on=DoneOn.SAMPLE)
    confirmed = {"confirmed_by_id": owner.id, "confirmed_at": func.now()}
    await make_attempt(session, step, sample, state=AttemptState.DONE, **confirmed)

    with pytest.raises(IntegrityError, match="attempts_confirmed_check"):
        await make_attempt(session, step, sample, **confirmed)


async def test_outdated_version_is_refused(
    session: AsyncSession, series: Series, sample: Sample
) -> None:
    attempt = await make_attempt(
        session, await make_step(session, series, done_on=DoneOn.SAMPLE), sample
    )
    await session.execute(text("UPDATE attempts SET version = version + 1"))

    attempt.is_main = True
    with pytest.raises(StaleDataError):
        await session.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM attempts",
        "UPDATE attempts SET series_step_id = series_step_id",
        "UPDATE attempts SET sample_id = sample_id",
        "UPDATE attempts SET piece_id = piece_id",
        "UPDATE attempts SET synthesis_id = synthesis_id",
    ],
)
async def test_api_cannot_delete_or_move_an_attempt(session: AsyncSession, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
