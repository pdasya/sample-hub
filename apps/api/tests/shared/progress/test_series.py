"""Steps that can be done now, and percentages. All samples are invented."""

from uuid import UUID

import pytest
from sqlalchemy import Select, event, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.app.add_invented_series import add_invented_series
from sample_hub_api.shared.db.samples import Sample, Series
from sample_hub_api.shared.db.steps import SeriesStep, StepType
from sample_hub_api.shared.progress.cells import CellStatus
from sample_hub_api.shared.progress.series import (
    Completion,
    PlannedStep,
    SeriesProgress,
    find_progress,
    work_out_progress,
)
from tests.factories import make_account, make_personal_workspace, make_sample, make_series

TO_DO, IN_PROGRESS, DONE, REDO, SKIPPED = (
    CellStatus.TO_DO,
    CellStatus.IN_PROGRESS,
    CellStatus.DONE,
    CellStatus.REDO,
    CellStatus.SKIPPED,
)
SAMPLE, OTHER_SAMPLE = UUID(int=101), UUID(int=102)
WEIGHING, SYNTHESIS, ANNEALING, MEASUREMENT = [UUID(int=number) for number in range(1, 5)]


def _plan(*, optional: UUID | None = None, hidden: UUID | None = None) -> list[PlannedStep]:
    """Each step waits for the one before it."""
    ids = [WEIGHING, SYNTHESIS, ANNEALING, MEASUREMENT]
    return [
        PlannedStep(
            step_id,
            is_optional=step_id == optional,
            is_hidden=step_id == hidden,
            required_ids=ids[max(place - 1, 0) : place],
        )
        for place, step_id in enumerate(ids)
    ]


def _cells(*statuses: CellStatus) -> dict[UUID, CellStatus]:
    return dict(zip([WEIGHING, SYNTHESIS, ANNEALING, MEASUREMENT], statuses, strict=True))


@pytest.mark.parametrize(
    ("done", "total", "percent"),
    [
        (0, 0, None),
        (0, 3, 0),
        (1, 3, 33),
        (2, 3, 67),
        (1, 8, 13),
        # The example of the requirements: 62.7 %.
        (481, 767, 63),
        # 99.99 %, but not everything.
        (9999, 10000, 99),
        (3, 3, 100),
    ],
)
def test_percent_is_100_only_when_everything_is_done(
    done: int, total: int, percent: int | None
) -> None:
    assert Completion(done, total).percent == percent


@pytest.mark.parametrize(
    ("before", "holding"),
    [
        ((DONE, DONE, DONE), ()),
        ((DONE, DONE, TO_DO), (ANNEALING,)),
        ((DONE, DONE, IN_PROGRESS), (ANNEALING,)),
        ((DONE, DONE, REDO), (ANNEALING,)),
        # Only the step directly before it counts, also when an earlier one was opened again.
        ((DONE, REDO, DONE), ()),
        ((DONE, DONE, SKIPPED), ()),
        # What a skipped step waits for still has to be done.
        ((DONE, TO_DO, SKIPPED), (SYNTHESIS,)),
        ((TO_DO, SKIPPED, SKIPPED), (WEIGHING,)),
    ],
)
@pytest.mark.parametrize("status", [TO_DO, IN_PROGRESS, REDO])
def test_step_waits_for_what_is_not_done(
    before: tuple[CellStatus, ...], holding: tuple[UUID, ...], status: CellStatus
) -> None:
    progress = work_out_progress(_plan(), {SAMPLE: _cells(*before, status)})

    assert progress.waits_for[SAMPLE][MEASUREMENT] == holding


@pytest.mark.parametrize(
    ("before", "holding"),
    [((DONE, DONE, TO_DO), ()), ((DONE, TO_DO, TO_DO), (SYNTHESIS,)), ((DONE, TO_DO, DONE), ())],
)
def test_hidden_step_does_not_hold_up_later_ones(
    before: tuple[CellStatus, ...], holding: tuple[UUID, ...]
) -> None:
    progress = work_out_progress(_plan(hidden=ANNEALING), {SAMPLE: _cells(*before, TO_DO)})

    assert progress.waits_for[SAMPLE][MEASUREMENT] == holding
    assert ANNEALING not in progress.waits_for[SAMPLE]


def test_step_waits_for_all_its_requirements_in_the_order_of_the_plan() -> None:
    *before, measurement = _plan()
    plan = [*before, measurement._replace(required_ids=[ANNEALING, WEIGHING])]

    progress = work_out_progress(plan, {SAMPLE: _cells(TO_DO, TO_DO, TO_DO, TO_DO)})

    assert progress.waits_for[SAMPLE][MEASUREMENT] == (WEIGHING, ANNEALING)


def test_done_and_skipped_steps_are_not_open() -> None:
    progress = work_out_progress(_plan(), {SAMPLE: _cells(DONE, SKIPPED, TO_DO, TO_DO)})

    assert progress.waits_for == {SAMPLE: {ANNEALING: (), MEASUREMENT: (ANNEALING,)}}


def test_skipped_step_does_not_count() -> None:
    progress = work_out_progress(
        _plan(),
        {
            SAMPLE: _cells(DONE, DONE, SKIPPED, TO_DO),
            OTHER_SAMPLE: _cells(DONE, REDO, IN_PROGRESS, TO_DO),
        },
    )

    assert progress.completion == Completion(3, 7)
    assert progress.samples == {SAMPLE: Completion(2, 3), OTHER_SAMPLE: Completion(1, 4)}
    assert progress.steps == {
        WEIGHING: Completion(2, 2),
        SYNTHESIS: Completion(1, 2),
        ANNEALING: Completion(0, 1),
        MEASUREMENT: Completion(0, 2),
    }


def test_optional_step_counts_only_for_itself() -> None:
    progress = work_out_progress(
        _plan(optional=ANNEALING), {SAMPLE: _cells(DONE, DONE, DONE, TO_DO)}
    )

    assert progress.completion == progress.samples[SAMPLE] == Completion(2, 3)
    assert progress.steps[ANNEALING] == Completion(1, 1)


def test_hidden_step_does_not_count() -> None:
    progress = work_out_progress(_plan(hidden=ANNEALING), {SAMPLE: _cells(DONE, DONE, DONE, TO_DO)})

    assert progress.completion == progress.samples[SAMPLE] == Completion(2, 3)
    assert ANNEALING not in progress.steps


def test_dropped_sample_does_not_count_and_has_nothing_to_do() -> None:
    progress = work_out_progress(
        _plan(),
        {SAMPLE: _cells(DONE, TO_DO, TO_DO, TO_DO), OTHER_SAMPLE: _cells(*[DONE] * 4)},
        dropped={SAMPLE},
    )

    assert progress.completion == Completion(4, 4)
    assert progress.steps[SYNTHESIS] == Completion(1, 1)
    assert progress.samples.keys() == progress.waits_for.keys() == {OTHER_SAMPLE}
    assert progress.statuses.keys() == {SAMPLE, OTHER_SAMPLE}


async def test_series_without_steps_has_no_percentage(session: AsyncSession) -> None:
    owner = await make_account(session)
    series = await make_series(session, await make_personal_workspace(session, owner), owner)
    sample = await make_sample(session, series)

    progress = (await find_progress(session, _samples_of(series)))[series.id]

    assert progress.completion.percent is None
    assert progress.samples == {sample.id: Completion(0, 0)}


# Worked out by hand from the tables in test_cells.py. Dropped: 15, 47 and 100 of the crystals and 6
# of the sintered samples.


async def test_crystals_match_the_example_worked_out_by_hand(session: AsyncSession) -> None:
    series = (await add_invented_series(session)).crystals

    progress = (await find_progress(session, _samples_of(series)))[series.id]

    assert await _by_code(session, series, progress.steps) == {
        # Batches 1 to 17, without 15 and 47.
        "weighing": Completion(83, 97),
        # Batches 1 to 15.
        "synthesis": Completion(73, 97),
        # Optional. Batches 1 to 11, and batch 14 skips it.
        "xrd": Completion(53, 92),
        # Batches 1 to 11, except number 38.
        "annealing": Completion(52, 97),
        # Batches 1 to 6 without 15 and 21, then 32, 33 and 37. Number 21 skips it.
        "seebeck_resistivity": Completion(31, 96),
    }
    assert progress.completion == Completion(83 + 73 + 52 + 31, 97 * 3 + 96)
    # 239 of 387 is 61.8 %.
    assert progress.completion.percent == 62
    assert await _count_ready(session, series, progress) == {
        # Batches 18 to 20 without number 100.
        "weighing": 14,
        # Batches 16 and 17.
        "synthesis": 10,
        # Batches 12, 13 and 15.
        "xrd": 15,
        # Number 38, and batches 12 to 15.
        "annealing": 21,
        # 31, 34, 35, 36, 39 and 40, and batches 9 to 11 without 47.
        "seebeck_resistivity": 20,
    }


async def test_sintered_samples_match_the_example_worked_out_by_hand(session: AsyncSession) -> None:
    series = (await add_invented_series(session)).sintered

    progress = (await find_progress(session, _samples_of(series)))[series.id]

    assert await _by_code(session, series, progress.steps) == {
        "weighing": Completion(7, 7),
        "synthesis": Completion(5, 7),
        "xrd": Completion(5, 7),
        "sintering": Completion(4, 7),
        "density": Completion(3, 7),
        "cutting": Completion(2, 7),
        "seebeck_resistivity": Completion(2, 7),
        "thermal": Completion(1, 7),
        "hall": Completion(0, 7),
    }
    # 29 of 56 is 51.8 %. Hall is optional.
    assert progress.completion == Completion(29, 56)
    assert progress.completion.percent == 52
    assert await _count_ready(session, series, progress) == {
        "synthesis": 2,
        "sintering": 1,
        "density": 1,
        "cutting": 1,
        "thermal": 1,
        "hall": 2,
    }


async def test_series_are_kept_apart(session: AsyncSession) -> None:
    invented = await add_invented_series(session)
    both = [invented.crystals, invented.sintered]
    together = await find_progress(
        session, select(Sample.id).where(Sample.series_id.in_([series.id for series in both]))
    )

    assert together == {
        series.id: (await find_progress(session, _samples_of(series)))[series.id] for series in both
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
        (progress,) = (await find_progress(session, samples.limit(number_of_samples))).values()
        assert len(progress.statuses) == number_of_samples
        return len(statements)

    assert await count_statements(2) == await count_statements(20) > 0


def _samples_of(series: Series) -> Select[UUID]:
    return select(Sample.id).where(Sample.series_id == series.id)


async def _by_code[Value](
    session: AsyncSession, series: Series, by_step: dict[UUID, Value]
) -> dict[str | None, Value]:
    codes = await session.execute(
        select(SeriesStep.id, StepType.code)
        .join(StepType, StepType.id == SeriesStep.step_type_id)
        .where(SeriesStep.series_id == series.id)
    )
    return {code: by_step[step_id] for step_id, code in codes if step_id in by_step}


async def _count_ready(
    session: AsyncSession, series: Series, progress: SeriesProgress
) -> dict[str | None, int]:
    """The samples that can be put through a step now, by the code of the step."""
    ready: dict[UUID, int] = {}
    for steps in progress.waits_for.values():
        for step_id, holding in steps.items():
            if not holding:
                ready[step_id] = ready.get(step_id, 0) + 1
    return await _by_code(session, series, ready)
