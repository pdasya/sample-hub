"""Creating the samples of a series from the grid of its parameters."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import product
from typing import Any
from uuid import UUID

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.series.service import NewSeries, add_series, lock_series
from sample_hub_api.shared.access.series import find_series_role, open_series_ids
from sample_hub_api.shared.db.quantities import Unit
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    SampleTag,
    SeriesParameter,
)
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.quantities import to_si

# Far above real use. One request writes all of them, and one event lists them.
MAX_NEW_SAMPLES = 1000

SAMPLE_FIELDS = ("workspace_id", "series_id", "label", "storage_place", "responsible_id")
VALUE_FIELDS = ("sample_id", "parameter_id", "value")
TAG_FIELDS = ("sample_id", "name")


class UnknownParametersError(Exception):
    """`indexes` says which of the parameters in the request the series does not have."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


class ValueRangeError(Exception):
    """`places` has the index of the parameter and of the value for each that cannot be stored."""

    def __init__(self, places: Sequence[tuple[int, int]]) -> None:
        super().__init__(places)
        self.places = places


class SourceSampleNotFoundError(Exception):
    """Also if its series is closed to this person."""


class LabelsTakenError(Exception):
    def __init__(self, labels: Sequence[str]) -> None:
        super().__init__(labels)
        self.labels = labels


@dataclass(frozen=True, slots=True)
class GridParameter:
    """The values in the unit of the parameter, with the decimal places that were typed."""

    parameter_id: UUID
    values: Sequence[Decimal]


@dataclass(frozen=True, slots=True)
class LabelPattern:
    """The text around the number, and the number of digits it is filled up to with zeros."""

    before: str
    digits: int
    after: str

    def label(self, number: int) -> str:
        return f"{self.before}{number:0{self.digits}}{self.after}"


@dataclass(frozen=True, slots=True)
class FirstSamples:
    """The samples of a series that does not exist yet. `values` has the index of a parameter of the
    series with its values.
    """

    values: Sequence[tuple[int, Sequence[Decimal]]]
    left_out: Collection[tuple[int, ...]]
    label_pattern: LabelPattern
    first_number: int


@dataclass(frozen=True, slots=True)
class CreatedSample:
    id: UUID
    label: str
    values: Mapping[UUID, Decimal]


@dataclass(frozen=True, slots=True)
class _SharedFields:
    storage_place: str | None = None
    responsible_id: UUID | None = None
    tags: Sequence[str] = ()


async def create_series(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    new: NewSeries,
    samples: FirstSamples | None,
) -> UUID:
    """With all its samples, or neither the series nor any of them."""
    series_id, parameter_ids = await add_series(session, actor_id, workspace_id, new)
    if samples is not None:
        await _add_samples(
            session,
            actor_id,
            workspace_id,
            series_id,
            parameters=[
                GridParameter(parameter_ids[index], values) for index, values in samples.values
            ],
            left_out=samples.left_out,
            label_pattern=samples.label_pattern,
            first_number=samples.first_number,
        )
    await session.commit()
    return series_id


async def find_taken_labels(
    session: AsyncSession, workspace_id: UUID, labels: Sequence[str]
) -> list[str]:
    """Those of `labels` that samples of the workspace have, whatever the letter case, in the same
    order. Also from series that the person does not see, because no other sample can have them.
    """
    # Not named `label`: inside the subquery that would be the column of the samples.
    wanted = func.unnest(cast(labels, ARRAY(Text))).column_valued("wanted")
    taken = select(Sample.id).where(
        Sample.workspace_id == workspace_id, func.lower(Sample.label) == func.lower(wanted)
    )
    found = set(await session.scalars(select(wanted).where(taken.exists())))
    return [label for label in labels if label in found]


async def create_samples(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    *,
    parameters: Sequence[GridParameter],
    left_out: Collection[tuple[int, ...]],
    label_pattern: LabelPattern,
    first_number: int,
    copy_from_sample_id: UUID | None,
    version: int,
) -> list[CreatedSample]:
    """One sample for each combination of the values, without those `left_out`, which are given by
    the index of the value of each parameter. The last parameter changes first. Creates all samples
    or none.
    """
    await lock_series(session, actor_id, workspace_id, series_id, version)
    created = await _add_samples(
        session,
        actor_id,
        workspace_id,
        series_id,
        parameters=parameters,
        left_out=left_out,
        label_pattern=label_pattern,
        first_number=first_number,
        copy_from_sample_id=copy_from_sample_id,
    )
    await session.commit()
    return created


async def _add_samples(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    *,
    parameters: Sequence[GridParameter],
    left_out: Collection[tuple[int, ...]],
    label_pattern: LabelPattern,
    first_number: int,
    copy_from_sample_id: UUID | None = None,
) -> list[CreatedSample]:
    await _check_values(session, series_id, parameters)
    shared = _SharedFields()
    if copy_from_sample_id is not None:
        shared = await _load_shared_fields(
            session, actor_id, workspace_id, series_id, copy_from_sample_id
        )

    combinations = [
        {
            parameter.parameter_id: parameter.values[index]
            for parameter, index in zip(parameters, indexes, strict=True)
        }
        for indexes in product(*(range(len(parameter.values)) for parameter in parameters))
        if indexes not in left_out
    ]
    labels = [
        label_pattern.label(number) for number, _ in enumerate(combinations, start=first_number)
    ]
    samples = await _insert_samples(session, workspace_id, series_id, labels, shared)
    values = await _insert_values(session, series_id, samples, combinations)
    tags = await _insert_tags(session, samples, shared.tags)
    record_event(
        session,
        actor_id=actor_id,
        action="sample.created",
        changes=[
            *(_added("sample", sample, SAMPLE_FIELDS) for sample in samples),
            *(_added("sample_parameter_value", value, VALUE_FIELDS) for value in values),
            *(_added("sample_tag", tag, TAG_FIELDS) for tag in tags),
        ],
        sample_ids=[sample.id for sample in samples],
    )
    # From the rows, which say 1500 for a typed 1.5e3.
    stored: dict[UUID, dict[UUID, Decimal]] = {sample.id: {} for sample in samples}
    for value in values:
        stored[value.sample_id][value.parameter_id] = value.value
    return [CreatedSample(sample.id, sample.label, stored[sample.id]) for sample in samples]


async def _check_values(
    session: AsyncSession, series_id: UUID, parameters: Sequence[GridParameter]
) -> None:
    rows = await session.execute(
        select(SeriesParameter.id, Unit)
        .join(Unit, Unit.id == SeriesParameter.unit_id)
        .where(SeriesParameter.series_id == series_id)
    )
    units = {parameter_id: unit for parameter_id, unit in rows}
    unknown = [
        index for index, parameter in enumerate(parameters) if parameter.parameter_id not in units
    ]
    if unknown:
        raise UnknownParametersError(unknown)
    wrong = [
        (index, value_index)
        for index, parameter in enumerate(parameters)
        for value_index, value in enumerate(parameter.values)
        if not _fits(value, units[parameter.parameter_id])
    ]
    if wrong:
        raise ValueRangeError(wrong)


def _fits(value: Decimal, unit: Unit) -> bool:
    try:
        to_si(value, unit)
    except ValueError:
        return False
    return True


async def _load_shared_fields(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, series_id: UUID, sample_id: UUID
) -> _SharedFields:
    """What does not depend on the parameters. The nominal composition does, and the synthesis and
    the reason for dropping belong to the one sample.
    """
    source = await session.scalar(
        select(Sample).where(
            Sample.id == sample_id,
            Sample.workspace_id == workspace_id,
            Sample.series_id.in_(open_series_ids(actor_id)),
        )
    )
    if source is None:
        raise SourceSampleNotFoundError
    tags = await session.scalars(
        select(SampleTag.name).where(SampleTag.sample_id == sample_id).order_by(SampleTag.id)
    )
    responsible_id = source.responsible_id
    # The person may have left the workspace, or not see this series.
    if responsible_id is not None and not await find_series_role(
        session, responsible_id, workspace_id, series_id
    ):
        responsible_id = None
    return _SharedFields(source.storage_place, responsible_id, tags.all())


async def _insert_samples(
    session: AsyncSession,
    workspace_id: UUID,
    series_id: UUID,
    labels: Sequence[str],
    shared: _SharedFields,
) -> list[Sample]:
    """In the order of the labels."""
    # Skipping the taken ones shows all of them at once, also those that someone else is adding at
    # this moment. Without a commit the others are not saved.
    inserted = await session.scalars(
        insert(Sample)
        .values(
            [
                {
                    "workspace_id": workspace_id,
                    "series_id": series_id,
                    "label": label,
                    "storage_place": shared.storage_place,
                    "responsible_id": shared.responsible_id,
                }
                for label in labels
            ]
        )
        .on_conflict_do_nothing(index_elements=[Sample.workspace_id, func.lower(Sample.label)])
        .returning(Sample)
    )
    samples = {sample.label: sample for sample in inserted}
    taken = [label for label in labels if label not in samples]
    if taken:
        raise LabelsTakenError(taken)
    return [samples[label] for label in labels]


async def _insert_values(
    session: AsyncSession,
    series_id: UUID,
    samples: Sequence[Sample],
    combinations: Sequence[Mapping[UUID, Decimal]],
) -> list[SampleParameterValue]:
    """In the order of the samples and then of the parameters."""
    rows: list[dict[str, Any]] = [
        {
            "sample_id": sample.id,
            "parameter_id": parameter_id,
            "series_id": series_id,
            "value": value,
        }
        for sample, combination in zip(samples, combinations, strict=True)
        for parameter_id, value in combination.items()
    ]
    if not rows:
        return []
    # Many rows in each statement. Adding the objects to the session would send one for each value.
    inserted = await session.scalars(
        insert(SampleParameterValue).returning(SampleParameterValue), rows
    )
    values = {(value.sample_id, value.parameter_id): value for value in inserted}
    return [values[row["sample_id"], row["parameter_id"]] for row in rows]


async def _insert_tags(
    session: AsyncSession, samples: Sequence[Sample], names: Sequence[str]
) -> list[SampleTag]:
    rows: list[dict[str, Any]] = [
        {"sample_id": sample.id, "name": name} for sample in samples for name in names
    ]
    if not rows:
        return []
    inserted = await session.scalars(insert(SampleTag).returning(SampleTag), rows)
    tags = {(tag.sample_id, tag.name): tag for tag in inserted}
    return [tags[row["sample_id"], row["name"]] for row in rows]


def _added(
    kind: str, row: Sample | SampleParameterValue | SampleTag, fields: Sequence[str]
) -> Change:
    return Change(
        kind=kind, id=row.id, old=None, new={field: getattr(row, field) for field in fields}
    )
