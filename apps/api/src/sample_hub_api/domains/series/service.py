"""Series and their parameters."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.events import Change, record_event

# Far above real use. Every list of series holds all of them.
MAX_PARAMETERS = 50


class SeriesNotFoundError(Exception):
    """Also if the series is in another workspace."""


class ParameterNotFoundError(Exception):
    pass


class EditConflictError(Exception):
    """Someone else changed the series after it was loaded."""


class NameTakenError(Exception):
    """The series has another parameter with this name."""


class TooManyParametersError(Exception):
    pass


class ParameterHasValuesError(Exception):
    """Removing the parameter would remove another number of values than the person agreed to."""


@dataclass(frozen=True, slots=True)
class SeriesDetails:
    series: Series
    owner_name: str
    # With the number of samples that have a value.
    parameters: Sequence[tuple[SeriesParameter, int]]


async def list_series(
    session: AsyncSession, workspace_id: UUID, *, series_id: UUID | None = None
) -> list[SeriesDetails]:
    """The newest first."""
    query = (
        select(Series, Account.name)
        .join(Account, Account.id == Series.owner_id)
        .where(Series.workspace_id == workspace_id)
        .order_by(Series.id.desc())
    )
    if series_id is not None:
        query = query.where(Series.id == series_id)
    rows = (await session.execute(query)).all()

    value_count = (
        select(func.count())
        .where(SampleParameterValue.parameter_id == SeriesParameter.id)
        .scalar_subquery()
    )
    parameters = defaultdict(list)
    for parameter, count in await session.execute(
        select(SeriesParameter, value_count)
        .where(SeriesParameter.series_id.in_([series.id for series, _ in rows]))
        .order_by(SeriesParameter.id)
    ):
        parameters[parameter.series_id].append((parameter, count))
    return [SeriesDetails(series, owner_name, parameters[series.id]) for series, owner_name in rows]


async def get_series(session: AsyncSession, workspace_id: UUID, series_id: UUID) -> SeriesDetails:
    found = await list_series(session, workspace_id, series_id=series_id)
    if not found:
        raise SeriesNotFoundError
    return found[0]


async def create_series(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    *,
    name: str,
    formula: str | None,
    parameters: Sequence[tuple[str, str | None]],
) -> UUID:
    """The person who creates a series is its owner. `parameters` are names with units."""
    series = Series(workspace_id=workspace_id, name=name, formula=formula, owner_id=actor_id)
    session.add(series)
    await session.flush()
    changes = [
        Change(
            kind="series",
            id=series.id,
            old=None,
            new={
                "workspace_id": workspace_id,
                "name": name,
                "formula": formula,
                "owner_id": actor_id,
            },
        )
    ]
    for parameter_name, unit in parameters:
        parameter = SeriesParameter(series_id=series.id, name=parameter_name, unit=unit)
        session.add(parameter)
        # One by one: the order of the ids is the order of the parameters.
        await session.flush()
        changes.append(
            Change(
                kind="series_parameter", id=parameter.id, old=None, new=_parameter_state(parameter)
            )
        )
    record_event(session, actor_id=actor_id, action="series.created", changes=changes)
    await session.commit()
    return series.id


async def change_series(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    *,
    name: str,
    formula: str | None,
    version: int,
) -> None:
    series = await _lock_series(session, workspace_id, series_id, version)
    old = {"name": series.name, "formula": series.formula}
    new = {"name": name, "formula": formula}
    changed = [field for field in new if old[field] != new[field]]
    if not changed:
        return
    series.name = name
    series.formula = formula
    change = Change(
        kind="series",
        id=series.id,
        old={field: old[field] for field in changed},
        new={field: new[field] for field in changed},
    )
    record_event(session, actor_id=actor_id, action="series.changed", changes=[change])
    await session.commit()


async def add_parameter(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    *,
    name: str,
    unit: str | None,
    version: int,
) -> None:
    series = await _lock_series(session, workspace_id, series_id, version)
    await _check_name_is_free(session, series_id, name)
    count = await session.scalar(select(func.count()).where(SeriesParameter.series_id == series_id))
    if (count or 0) >= MAX_PARAMETERS:
        raise TooManyParametersError
    parameter = SeriesParameter(series_id=series_id, name=name, unit=unit)
    session.add(parameter)
    _raise_version(series)
    await session.flush()
    change = Change(
        kind="series_parameter", id=parameter.id, old=None, new=_parameter_state(parameter)
    )
    record_event(session, actor_id=actor_id, action="series_parameter.added", changes=[change])
    await session.commit()


async def rename_parameter(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    parameter_id: UUID,
    *,
    name: str,
    version: int,
) -> None:
    series = await _lock_series(session, workspace_id, series_id, version)
    parameter = await _find_parameter(session, series_id, parameter_id)
    if parameter.name == name:
        return
    await _check_name_is_free(session, series_id, name)
    old = _parameter_state(parameter)
    parameter.name = name
    _raise_version(series)
    change = Change(
        kind="series_parameter", id=parameter.id, old=old, new=_parameter_state(parameter)
    )
    record_event(session, actor_id=actor_id, action="series_parameter.renamed", changes=[change])
    await session.commit()


async def remove_parameter(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    parameter_id: UUID,
    *,
    version: int,
    value_count: int,
) -> None:
    """Removes its values too, if there are as many as `value_count`. The event keeps them, and
    the history of each sample that had one shows it.
    """
    # The stronger lock also waits for everyone who is adding or changing a value, see
    # "Series and samples" in docs/database.md.
    series = await _lock_series(session, workspace_id, series_id, version, against_samples=True)
    parameter = await _find_parameter(session, series_id, parameter_id)
    # The rows that are really deleted, so that the event cannot miss a change made meanwhile.
    values = sorted(
        await session.execute(
            delete(SampleParameterValue)
            .where(SampleParameterValue.parameter_id == parameter_id)
            .returning(
                SampleParameterValue.sample_id, SampleParameterValue.id, SampleParameterValue.value
            )
        )
    )
    if len(values) != value_count:
        raise ParameterHasValuesError  # without a commit nothing is removed
    sample_ids = [value.sample_id for value in values]
    changes = [
        Change(kind="series_parameter", id=parameter.id, old=_parameter_state(parameter), new=None),
        *(
            Change(
                kind="sample_parameter_value",
                id=value.id,
                old={
                    "sample_id": value.sample_id,
                    "parameter_id": parameter_id,
                    "value": value.value,
                },
                new=None,
            )
            for value in values
        ),
    ]
    if sample_ids:
        await session.execute(
            update(Sample).where(Sample.id.in_(sample_ids)).values(version=Sample.version + 1)
        )
    await session.delete(parameter)
    _raise_version(series)
    record_event(
        session,
        actor_id=actor_id,
        action="series_parameter.removed",
        changes=changes,
        sample_ids=sample_ids,
    )
    await session.commit()


async def _lock_series(
    session: AsyncSession,
    workspace_id: UUID,
    series_id: UUID,
    version: int,
    *,
    against_samples: bool = False,
) -> Series:
    """The series as it is now, locked until the transaction ends.

    Samples can still be added and changed meanwhile, unless `against_samples` is set.
    """
    series = await session.scalar(
        select(Series)
        .where(Series.id == series_id, Series.workspace_id == workspace_id)
        .with_for_update(key_share=not against_samples)
    )
    if series is None:
        raise SeriesNotFoundError
    if series.version != version:
        raise EditConflictError
    return series


async def _find_parameter(
    session: AsyncSession, series_id: UUID, parameter_id: UUID
) -> SeriesParameter:
    parameter = await session.scalar(
        select(SeriesParameter).where(
            SeriesParameter.id == parameter_id, SeriesParameter.series_id == series_id
        )
    )
    if parameter is None:
        raise ParameterNotFoundError
    return parameter


async def _check_name_is_free(session: AsyncSession, series_id: UUID, name: str) -> None:
    """Call it after `_lock_series()`, so that nobody takes the name in between."""
    taken = await session.scalar(
        select(SeriesParameter.id).where(
            SeriesParameter.series_id == series_id, SeriesParameter.name == name
        )
    )
    if taken is not None:
        raise NameTakenError


def _raise_version(series: Series) -> None:
    # Parameters have no version of their own. Any change of the row raises it.
    series.updated_at = func.now()


def _parameter_state(parameter: SeriesParameter) -> dict[str, object]:
    # A removed parameter has no row any more, so the event itself says whose it was.
    return {"series_id": parameter.series_id, "name": parameter.name, "unit": parameter.unit}
