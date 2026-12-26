"""How far a series has come: which steps can be done now, and what percentage is done.

Like the status of a cell, both are only worked out, from here for every screen, queue and export.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.samples import Sample
from sample_hub_api.shared.db.steps import SeriesStep, StepRequirement
from sample_hub_api.shared.progress.cells import CellStatus, CellStatuses, find_cell_statuses

_CLOSED = {CellStatus.DONE, CellStatus.SKIPPED}


class Completion(NamedTuple):
    """In cells: one step of one sample."""

    done: int
    total: int

    @property
    def percent(self) -> int | None:
        """Rounded, but 100 only when everything is done. None if there is nothing to do."""
        if self.total == 0:
            return None
        if self.done == self.total:
            return 100
        return min(99, (200 * self.done + self.total) // (2 * self.total))


class PlannedStep(NamedTuple):
    id: UUID
    is_optional: bool
    is_hidden: bool
    required_ids: Sequence[UUID]


@dataclass(frozen=True, slots=True)
class SeriesProgress:
    """Only of the samples that were asked for. The keys are IDs of samples and of steps."""

    # Also of hidden steps and dropped samples.
    statuses: CellStatuses
    # Every step that still has to be done, begun or not, with the steps that hold it up in the
    # order of the plan. If there are none, it can be done now. Without hidden steps and dropped
    # samples.
    waits_for: dict[UUID, dict[UUID, tuple[UUID, ...]]]
    # Without skipped, optional and hidden steps and dropped samples.
    completion: Completion
    samples: dict[UUID, Completion]
    # Every visible step, so an optional one has a number of its own here.
    steps: dict[UUID, Completion]


async def find_progress(
    session: AsyncSession, sample_ids: Select[UUID]
) -> dict[UUID, SeriesProgress]:
    """By the ID of the series, for the samples that the query `sample_ids` selects.

    A series without a selected sample is missing. The rules for `sample_ids` are those of
    `find_cell_statuses()`: it has to check what the person may see.
    """
    found = await find_cell_statuses(session, sample_ids)
    samples = await session.execute(
        select(Sample.id, Sample.series_id, Sample.drop_reason.is_not(None)).where(
            Sample.id.in_(sample_ids)
        )
    )
    statuses: dict[UUID, CellStatuses] = defaultdict(dict)
    dropped: set[UUID] = set()
    for sample_id, series_id, is_dropped in samples:
        # Someone else may have added the sample since the statuses were read.
        if sample_id not in found:
            continue
        statuses[series_id][sample_id] = found[sample_id]
        if is_dropped:
            dropped.add(sample_id)
    plans = await _find_plans(session, statuses)
    return {
        series_id: work_out_progress(plans[series_id], cells, dropped)
        for series_id, cells in statuses.items()
    }


def work_out_progress(
    plan: Sequence[PlannedStep], statuses: CellStatuses, dropped: Set[UUID] = frozenset()
) -> SeriesProgress:
    """`plan` has all steps of the series in their order, `dropped` the dropped samples."""
    in_work = {sample_id: statuses[sample_id] for sample_id in statuses.keys() - dropped}
    steps = {step.id: step for step in plan}
    visible = [step for step in plan if not step.is_hidden]
    counted = [step.id for step in visible if not step.is_optional]
    samples = {
        sample_id: _complete(cells.get(step_id) for step_id in counted)
        for sample_id, cells in in_work.items()
    }
    return SeriesProgress(
        statuses=statuses,
        waits_for={
            sample_id: {
                step.id: _find_holding_steps(step, steps, cells)
                for step in visible
                if step.id in cells and cells[step.id] not in _CLOSED
            }
            for sample_id, cells in in_work.items()
        },
        completion=Completion(
            sum(sample.done for sample in samples.values()),
            sum(sample.total for sample in samples.values()),
        ),
        samples=samples,
        steps={
            step.id: _complete(cells.get(step.id) for cells in in_work.values()) for step in visible
        },
    )


def _complete(statuses: Iterable[CellStatus | None]) -> Completion:
    needed = [status for status in statuses if status not in {None, CellStatus.SKIPPED}]
    return Completion(needed.count(CellStatus.DONE), len(needed))


def _find_holding_steps(
    step: PlannedStep, steps: Mapping[UUID, PlannedStep], cells: Mapping[UUID, CellStatus]
) -> tuple[UUID, ...]:
    """The steps that have to be done before `step` and are not.

    A hidden or skipped step does not hold anything up itself, but what it requires still does.
    Otherwise a sample without annealing could be measured before its synthesis.
    """
    holding: set[UUID] = set()
    seen: set[UUID] = set()
    to_check = list(step.required_ids)
    while to_check:
        required = steps[to_check.pop()]
        if required.id in seen:
            continue
        seen.add(required.id)
        status = cells.get(required.id)
        if status == CellStatus.DONE:
            continue
        if required.is_hidden or status == CellStatus.SKIPPED:
            to_check.extend(required.required_ids)
        else:
            holding.add(required.id)
    return tuple(step_id for step_id in steps if step_id in holding)


async def _find_plans(
    session: AsyncSession, series_ids: Iterable[UUID]
) -> dict[UUID, list[PlannedStep]]:
    # In one query, so that a change of the plan is seen as a whole.
    rows = await session.execute(
        select(
            SeriesStep.series_id,
            SeriesStep.id,
            SeriesStep.is_optional,
            SeriesStep.is_hidden,
            func.array_remove(func.array_agg(StepRequirement.required_step_id), None),
        )
        .outerjoin(StepRequirement, StepRequirement.step_id == SeriesStep.id)
        .where(SeriesStep.series_id.in_(series_ids))
        .group_by(SeriesStep.id)
        .order_by(SeriesStep.position, SeriesStep.id)
    )
    plans: dict[UUID, list[PlannedStep]] = defaultdict(list)
    for series_id, step_id, is_optional, is_hidden, required_ids in rows:
        plans[series_id].append(PlannedStep(step_id, is_optional, is_hidden, required_ids))
    return plans
