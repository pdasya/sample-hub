"""The status of a cell. All samples are invented."""

from uuid import UUID

import pytest
from sqlalchemy import Select, event, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.app.add_invented_series import add_invented_series
from sample_hub_api.shared.db.attempts import AttemptState
from sample_hub_api.shared.db.pieces import PieceKind
from sample_hub_api.shared.db.samples import Sample, Series
from sample_hub_api.shared.db.steps import DoneOn, SeriesStep, SkippedStep, StepType
from sample_hub_api.shared.progress.cells import (
    CellStatus,
    PieceAttempt,
    decides_status,
    find_cell_statuses,
    find_replaced_pieces,
    work_out_status,
)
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

IN_PROGRESS, DONE, REDO = AttemptState.IN_PROGRESS, AttemptState.DONE, AttemptState.REDO
FIRST, SECOND = UUID(int=1), UUID(int=2)


@pytest.fixture
async def series(session: AsyncSession) -> Series:
    owner = await make_account(session)
    return await make_series(session, await make_personal_workspace(session, owner), owner)


@pytest.mark.parametrize(
    ("attempts", "expected"),
    [
        ([], CellStatus.TO_DO),
        ([(FIRST, IN_PROGRESS)], CellStatus.IN_PROGRESS),
        ([(FIRST, DONE)], CellStatus.DONE),
        ([(FIRST, REDO)], CellStatus.REDO),
        # Several pieces: Done, then Redo, then In progress, whatever the order.
        ([(FIRST, DONE), (SECOND, REDO)], CellStatus.DONE),
        ([(FIRST, REDO), (SECOND, DONE)], CellStatus.DONE),
        ([(FIRST, DONE), (SECOND, IN_PROGRESS)], CellStatus.DONE),
        ([(FIRST, IN_PROGRESS), (SECOND, DONE)], CellStatus.DONE),
        ([(FIRST, REDO), (SECOND, IN_PROGRESS)], CellStatus.REDO),
        ([(FIRST, IN_PROGRESS), (SECOND, REDO)], CellStatus.REDO),
        # Repeats on one piece: the latest counts, unless there is a confirmed result.
        ([(FIRST, REDO), (FIRST, IN_PROGRESS)], CellStatus.IN_PROGRESS),
        ([(FIRST, REDO), (FIRST, DONE)], CellStatus.DONE),
        ([(FIRST, REDO), (FIRST, IN_PROGRESS), (FIRST, REDO)], CellStatus.REDO),
        ([(FIRST, DONE), (FIRST, IN_PROGRESS)], CellStatus.DONE),
        ([(FIRST, DONE), (FIRST, REDO)], CellStatus.DONE),
        # The repeat on one piece does not end the Redo of another.
        ([(FIRST, REDO), (SECOND, REDO), (FIRST, IN_PROGRESS)], CellStatus.REDO),
        # A step on the whole sample or synthesis.
        ([(None, REDO), (None, IN_PROGRESS)], CellStatus.IN_PROGRESS),
        ([(None, REDO), (None, DONE)], CellStatus.DONE),
    ],
)
def test_status_follows_from_the_attempts(
    attempts: list[tuple[UUID | None, AttemptState]], expected: CellStatus
) -> None:
    assert work_out_status(PieceAttempt(*attempt) for attempt in attempts) == expected


@pytest.mark.parametrize(
    ("piece", "cell", "expected"),
    [
        (CellStatus.DONE, CellStatus.DONE, True),
        (CellStatus.REDO, CellStatus.DONE, False),
        (CellStatus.IN_PROGRESS, CellStatus.REDO, False),
        (CellStatus.IN_PROGRESS, CellStatus.IN_PROGRESS, True),
        (CellStatus.TO_DO, CellStatus.TO_DO, False),
        (CellStatus.DONE, CellStatus.SKIPPED, False),
    ],
)
def test_pieces_with_the_status_of_the_cell_decide_it(
    piece: CellStatus, cell: CellStatus, expected: bool
) -> None:
    assert decides_status(piece, cell) is expected


async def test_latest_attempt_is_the_one_added_last(session: AsyncSession, series: Series) -> None:
    sample = await make_sample(session, series)
    step = await make_step(session, series, done_on=DoneOn.SAMPLE)
    await make_attempt(session, step, sample, state=REDO, redo_reason="Invented reason")
    await make_attempt(session, step, sample)

    statuses = await find_cell_statuses(session, _samples_of(series))

    assert statuses == {sample.id: {step.id: CellStatus.IN_PROGRESS}}


async def test_skipped_step_is_skipped_for_one_sample_of_the_synthesis(
    session: AsyncSession, series: Series
) -> None:
    synthesis = await make_synthesis(session, series)
    first, second = [
        await make_sample(session, series, synthesis_id=synthesis.id) for _ in range(2)
    ]
    without_synthesis = await make_sample(session, series)
    xrd = await make_step(session, series, "xrd")
    await make_attempt(session, xrd, synthesis)
    session.add(SkippedStep(series_id=series.id, sample_id=first.id, series_step_id=xrd.id))
    await session.flush()

    assert await find_cell_statuses(session, _samples_of(series)) == {
        first.id: {xrd.id: CellStatus.SKIPPED},
        second.id: {xrd.id: CellStatus.IN_PROGRESS},
        without_synthesis.id: {xrd.id: CellStatus.TO_DO},
    }


async def test_moved_crystal_counts_for_its_new_sample(
    session: AsyncSession, series: Series
) -> None:
    old, new = [await make_sample(session, series) for _ in range(2)]
    crystal = await make_piece(session, old)
    annealing = await make_step(session, series)
    await make_attempt(session, annealing, crystal)

    crystal.sample_id = new.id
    await session.flush()

    assert await find_cell_statuses(session, _samples_of(series)) == {
        old.id: {annealing.id: CellStatus.TO_DO},
        new.id: {annealing.id: CellStatus.IN_PROGRESS},
    }


async def test_only_the_selected_samples_are_read(session: AsyncSession, series: Series) -> None:
    sample, _ = [await make_sample(session, series) for _ in range(2)]

    statuses = await find_cell_statuses(session, select(Sample.id).where(Sample.id == sample.id))
    assert statuses == {sample.id: {}}

    step = await make_step(session, series)
    statuses = await find_cell_statuses(session, select(Sample.id).where(Sample.id == sample.id))
    assert statuses == {sample.id: {step.id: CellStatus.TO_DO}}


# The two series of `add_invented_series()`, worked out by hand from what its docstrings say.
# D done, R redo, P in progress, - to do, S skipped.
_LETTERS = {
    "D": CellStatus.DONE,
    "R": CellStatus.REDO,
    "P": CellStatus.IN_PROGRESS,
    "-": CellStatus.TO_DO,
    "S": CellStatus.SKIPPED,
}

# Weighing, synthesis, XRD, annealing, S and ρ, SEM (hidden). One row is one batch of five samples.
_CRYSTAL_BATCHES = {
    1: ["DDDDDD"] * 5,
    **dict.fromkeys(range(2, 5), ["DDDDD-"] * 5),
    5: ["DDDDS-", *["DDDDD-"] * 4],
    6: ["DDDDD-"] * 5,
    7: ["DDDDR-", "DDDDD-", "DDDDD-", "DDDDR-", "DDDDP-"],
    8: ["DDDD--", "DDDDD-", "DDDR--", "DDDD--", "DDDD--"],
    9: ["DDDDP-"] * 5,
    **dict.fromkeys((10, 11), ["DDDD--"] * 5),
    12: ["DDPP--"] * 5,
    13: ["DDR---"] * 5,
    14: ["DDS---"] * 5,
    15: ["DD----"] * 5,
    16: ["DP----"] * 5,
    17: ["D-----"] * 5,
    18: ["R-----"] * 5,
    19: ["P-----"] * 5,
    20: ["------"] * 5,
}

# Weighing, synthesis, XRD, sintering, density, cutting, S and ρ, thermal, Hall.
_SINTERED = ["DDDDDDDD-", "DDDDD----", "DDDDR----", "DDDR-----", "DDDDDDDP-", "DDDD-----"]
_SINTERED += ["DP-------"] * 2


async def test_crystals_match_the_example_worked_out_by_hand(session: AsyncSession) -> None:
    invented = await add_invented_series(session)

    table = await _status_table(session, invented.crystals)

    codes = ("weighing", "synthesis", "xrd", "annealing", "seebeck_resistivity", "sem_edx")
    rows = [row for batch in range(1, 21) for row in _CRYSTAL_BATCHES[batch]]
    assert table == {
        f"INVENTED-{number:03}": _read_row(codes, row) for number, row in enumerate(rows, start=1)
    }


async def test_sintered_samples_match_the_example_worked_out_by_hand(session: AsyncSession) -> None:
    invented = await add_invented_series(session)

    table = await _status_table(session, invented.sintered)

    codes = (
        *("weighing", "synthesis", "xrd", "sintering", "density", "cutting"),
        *("seebeck_resistivity", "thermal", "hall"),
    )
    assert table == {
        f"INVENTED-SPS-{number:02}": _read_row(codes, row)
        for number, row in enumerate(_SINTERED, start=1)
    }


async def test_long_series_takes_as_many_statements_as_a_short_one(session: AsyncSession) -> None:
    samples = _samples_of((await add_invented_series(session)).crystals).order_by(Sample.id)
    statements: list[str] = []
    connection = (await session.connection()).sync_connection
    assert connection is not None
    event.listen(
        connection, "before_cursor_execute", lambda *arguments: statements.append(arguments[2])
    )

    async def count_statements(number_of_samples: int) -> int:
        statements.clear()
        found = await find_cell_statuses(session, samples.limit(number_of_samples))
        assert len(found) == number_of_samples
        return len(statements)

    assert await count_statements(2) == await count_statements(20) > 0


def _samples_of(series: Series) -> Select[UUID]:
    return select(Sample.id).where(Sample.series_id == series.id)


def _read_row(codes: tuple[str, ...], row: str) -> dict[str, CellStatus]:
    return {code: _LETTERS[letter] for code, letter in zip(codes, row, strict=True)}


async def _status_table(session: AsyncSession, series: Series) -> dict[str, dict[str, CellStatus]]:
    """By the label of the sample and the code of the step."""
    statuses = await find_cell_statuses(session, _samples_of(series))
    labels = dict(
        (
            await session.execute(
                select(Sample.id, Sample.label).where(Sample.series_id == series.id)
            )
        ).all()
    )
    codes = dict(
        (
            await session.execute(
                select(SeriesStep.id, StepType.code)
                .join(StepType, StepType.id == SeriesStep.step_type_id)
                .where(SeriesStep.series_id == series.id)
            )
        ).all()
    )
    return {
        labels[sample_id]: {codes[step_id] or "": status for step_id, status in steps.items()}
        for sample_id, steps in statuses.items()
    }


async def test_piece_is_replaced_if_all_its_attempts_are_in_history(
    session: AsyncSession, series: Series
) -> None:
    sample = await make_sample(session, series)
    sintering = await make_step(session, series, "sintering")
    on_bars = await make_step(session, series, done_on=DoneOn.BAR)
    old = await make_piece(session, sample, kind=PieceKind.PELLET)
    new = await make_piece(session, sample, kind=PieceKind.PELLET)
    old_bar, bar_in_use = [
        await make_piece(session, sample, kind=PieceKind.BAR, cut_from_id=old.id) for _ in range(2)
    ]
    await make_attempt(session, sintering, old, is_in_history=True)
    await make_attempt(session, sintering, new, is_in_history=True)
    await make_attempt(session, sintering, new)
    await make_attempt(session, on_bars, bar_in_use)
    pieces = [old, new, old_bar, bar_in_use, await make_piece(session, sample)]

    replaced = await find_replaced_pieces(
        session, {piece.id: piece.cut_from_id for piece in pieces}
    )

    assert replaced == {old.id, old_bar.id}
