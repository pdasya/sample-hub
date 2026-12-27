"""The matrix of a series: its samples, its steps and how far each sample has come with each."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ARRAY, Uuid, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.series.service import SeriesDetails, get_series
from sample_hub_api.shared.access.series import open_series_ids
from sample_hub_api.shared.db.samples import Sample, SampleParameterValue
from sample_hub_api.shared.progress.cells import CellStatus
from sample_hub_api.shared.progress.series import Completion, SeriesProgress, find_progress

_NOTHING_TO_DO = Completion(0, 0)


@dataclass(frozen=True, slots=True)
class MatrixCell:
    status: CellStatus
    # None if there is nothing left to do, or if the sample is dropped.
    waits_for: Sequence[UUID] | None


@dataclass(frozen=True, slots=True)
class MatrixStep:
    id: UUID
    completion: Completion


@dataclass(frozen=True, slots=True)
class MatrixRow:
    sample: Sample
    # By the ID of the parameter. A missing one is not known.
    values: Mapping[UUID, Decimal]
    # None for a dropped sample.
    completion: Completion | None
    # In the order of `Matrix.steps`.
    cells: Sequence[MatrixCell]


@dataclass(frozen=True, slots=True)
class Matrix:
    series: SeriesDetails
    completion: Completion
    # Without hidden steps.
    steps: Sequence[MatrixStep]
    rows: Sequence[MatrixRow]


async def load_matrix(
    session: AsyncSession, account_id: UUID, workspace_id: UUID, series_id: UUID
) -> Matrix:
    """The samples are in the order in which they were created, the dropped ones included."""
    # Each query sees what others have saved by then, so the order matters. The parameters are read
    # after the values: one that is removed in between is then missing from the answer instead of
    # looking as if nobody knew its values. The steps are read before the statuses, which then have
    # all of them.
    samples = (
        await session.scalars(
            select(Sample)
            .where(Sample.series_id == series_id, Sample.series_id.in_(open_series_ids(account_id)))
            .order_by(Sample.id)
        )
    ).all()
    values = await _load_values(session, series_id)
    series = await get_series(session, account_id, workspace_id, series_id)
    # Exactly the samples from above, so that the percentages count no sample that is not shown. One
    # array, because each ID as a parameter of its own could reach the limit of a statement, and
    # unnest(), because comparing with ANY of the array was several times slower.
    sample_ids = select(func.unnest(literal([sample.id for sample in samples], ARRAY(Uuid))))
    progress = (await find_progress(session, sample_ids)).get(series_id)
    step_ids = [details.step.id for details in series.steps if not details.step.is_hidden]
    if progress is None:  # no samples
        steps = [MatrixStep(step_id, _NOTHING_TO_DO) for step_id in step_ids]
        return Matrix(series, _NOTHING_TO_DO, steps, [])
    steps = [
        MatrixStep(step_id, progress.steps[step_id])
        for step_id in step_ids
        if step_id in progress.steps
    ]
    return Matrix(
        series=series,
        completion=progress.completion,
        steps=steps,
        rows=[
            MatrixRow(
                sample=sample,
                values=values.get(sample.id, {}),
                completion=progress.samples.get(sample.id),
                cells=_find_cells(progress, sample.id, steps),
            )
            for sample in samples
            if sample.id in progress.statuses
        ],
    )


def _find_cells(
    progress: SeriesProgress, sample_id: UUID, steps: Sequence[MatrixStep]
) -> list[MatrixCell]:
    statuses = progress.statuses[sample_id]
    waits_for = progress.waits_for.get(sample_id, {})
    return [MatrixCell(statuses[step.id], waits_for.get(step.id)) for step in steps]


async def _load_values(session: AsyncSession, series_id: UUID) -> dict[UUID, dict[UUID, Decimal]]:
    """By the ID of the sample, then of the parameter, in the order of the parameters."""
    rows = await session.execute(
        select(
            SampleParameterValue.sample_id,
            SampleParameterValue.parameter_id,
            SampleParameterValue.value,
        )
        .where(SampleParameterValue.series_id == series_id)
        .order_by(SampleParameterValue.parameter_id)
    )
    values: dict[UUID, dict[UUID, Decimal]] = defaultdict(dict)
    for sample_id, parameter_id, value in rows:
        values[sample_id][parameter_id] = value
    return values
