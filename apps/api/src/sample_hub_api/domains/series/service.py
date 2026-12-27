"""Series, their parameters and their steps."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.access.series import find_series_role, series_roles
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.quantities import Quantity, Unit
from sample_hub_api.shared.db.samples import (
    GroupAccess,
    Sample,
    SampleParameterValue,
    Series,
    SeriesParameter,
)
from sample_hub_api.shared.db.steps import SeriesStep, StepRequirement
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.quantities import UnitMismatchError, find_unit
from sample_hub_api.shared.step_plans import PlannedStep, check_types_and_names

# Far above real use. Every list of series holds all of them.
MAX_PARAMETERS = 50

# What the event of a new series keeps of its steps.
STEP_FIELDS = ("series_id", "step_type_id", "name", "done_on", "position", "is_optional")
REQUIREMENT_FIELDS = ("series_id", "step_id", "required_step_id")


class SeriesNotFoundError(Exception):
    """Also if the series is closed to this person or in another workspace."""


class NotAllowedError(Exception):
    """The right to do this was lost after the request was checked."""


class ParameterNotFoundError(Exception):
    pass


class EditConflictError(Exception):
    """Someone else changed the series after it was loaded."""


class NameTakenError(Exception):
    """The series has another parameter with this name."""


class ParameterUnitsError(Exception):
    """`indexes` says which of the new parameters have a unit that does not fit the quantity."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


class TooManyParametersError(Exception):
    pass


class ParameterHasValuesError(Exception):
    """Removing the parameter would remove another number of values than the person agreed to."""


@dataclass(frozen=True, slots=True)
class NewParameter:
    name: str
    quantity: str
    unit: str


@dataclass(frozen=True, slots=True)
class NewSeries:
    name: str
    formula: str | None
    parameters: Sequence[NewParameter]
    steps: Sequence[PlannedStep]


@dataclass(frozen=True, slots=True)
class ParameterDetails:
    """A parameter with the code of its quantity and the symbol of its unit."""

    parameter: SeriesParameter
    quantity: str
    unit: str
    # The number of samples that have a value.
    value_count: int

    def state(self) -> dict[str, object]:
        # A removed parameter has no row any more, so the event itself says whose it was.
        return {
            "series_id": self.parameter.series_id,
            "name": self.parameter.name,
            "quantity": self.quantity,
            "unit": self.unit,
        }


@dataclass(frozen=True, slots=True)
class StepDetails:
    step: SeriesStep
    required_step_ids: Sequence[UUID]


@dataclass(frozen=True, slots=True)
class SeriesDetails:
    """`role` is the one of the person who asks."""

    series: Series
    role: Role
    owner_name: str
    parameters: Sequence[ParameterDetails]
    steps: Sequence[StepDetails]


async def list_series(
    session: AsyncSession, account_id: UUID, workspace_id: UUID, *, series_id: UUID | None = None
) -> list[SeriesDetails]:
    """Those that this person may see, the newest first."""
    roles = series_roles()
    query = (
        select(Series, roles.c.role, Account.name)
        .join(roles, roles.c.series_id == Series.id)
        .join(Account, Account.id == Series.owner_id)
        .where(
            Series.workspace_id == workspace_id,
            roles.c.account_id == account_id,
            roles.c.role.is_not(None),
        )
        .order_by(Series.id.desc())
    )
    if series_id is not None:
        query = query.where(Series.id == series_id)
    rows = (await session.execute(query)).all()

    series_ids = [series.id for series, _, _ in rows]
    parameters = defaultdict(list)
    for details in await _load_parameters(session, SeriesParameter.series_id.in_(series_ids)):
        parameters[details.parameter.series_id].append(details)
    steps = defaultdict(list)
    for step in await _load_steps(session, series_ids):
        steps[step.step.series_id].append(step)
    return [
        SeriesDetails(series, Role(role), owner_name, parameters[series.id], steps[series.id])
        for series, role, owner_name in rows
    ]


async def get_series(
    session: AsyncSession, account_id: UUID, workspace_id: UUID, series_id: UUID
) -> SeriesDetails:
    found = await list_series(session, account_id, workspace_id, series_id=series_id)
    if not found:
        raise SeriesNotFoundError
    return found[0]


async def add_series(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, new: NewSeries
) -> tuple[UUID, list[UUID]]:
    """The IDs of the series and of its parameters. The person who creates a series is its owner.
    The whole workspace sees it. The caller commits.
    """
    series = Series(
        workspace_id=workspace_id,
        name=new.name,
        formula=new.formula,
        owner_id=actor_id,
        group_access=GroupAccess.VIEW,
    )
    session.add(series)
    await session.flush()
    changes = [
        Change(
            kind="series",
            id=series.id,
            old=None,
            new={
                "workspace_id": workspace_id,
                "name": new.name,
                "formula": new.formula,
                "owner_id": actor_id,
                "group_access": series.group_access,
            },
        )
    ]
    parameters = []
    mismatches = []
    for index, parameter in enumerate(new.parameters):
        try:
            parameters.append(await _insert_parameter(session, series.id, parameter))
        except UnitMismatchError:
            mismatches.append(index)
    if mismatches:
        raise ParameterUnitsError(mismatches)  # without a commit nothing is saved
    changes += parameters
    await check_types_and_names(session, workspace_id, new.steps)
    changes += await _insert_steps(session, series.id, new.steps)
    record_event(session, actor_id=actor_id, action="series.created", changes=changes)
    return series.id, [parameter.id for parameter in parameters]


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
    series = await lock_series(session, actor_id, workspace_id, series_id, version)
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
    new: NewParameter,
    *,
    version: int,
) -> None:
    series = await lock_series(session, actor_id, workspace_id, series_id, version)
    await _check_name_is_free(session, series_id, new.name)
    count = await session.scalar(select(func.count()).where(SeriesParameter.series_id == series_id))
    if (count or 0) >= MAX_PARAMETERS:
        raise TooManyParametersError
    change = await _insert_parameter(session, series_id, new)
    _raise_version(series)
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
    series = await lock_series(session, actor_id, workspace_id, series_id, version)
    details = await _find_parameter(session, series_id, parameter_id)
    if details.parameter.name == name:
        return
    await _check_name_is_free(session, series_id, name)
    old = details.state()
    details.parameter.name = name
    _raise_version(series)
    change = Change(kind="series_parameter", id=parameter_id, old=old, new=details.state())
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
    series = await lock_series(
        session, actor_id, workspace_id, series_id, version, against_samples=True
    )
    details = await _find_parameter(session, series_id, parameter_id)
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
        Change(kind="series_parameter", id=parameter_id, old=details.state(), new=None),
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
    await session.delete(details.parameter)
    _raise_version(series)
    record_event(
        session,
        actor_id=actor_id,
        action="series_parameter.removed",
        changes=changes,
        sample_ids=sample_ids,
    )
    await session.commit()


async def lock_series(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    version: int | None,
    *,
    action: Action = Action.EDIT,
    against_samples: bool = False,
) -> Series:
    """The series as it is now, locked until the transaction ends, if this person may do the action
    in it. `version` is None for a change that does not depend on the one that was loaded.

    Closing the series and changing a role in it take this lock too, so the right is checked again
    after waiting for it. Removing a person from the workspace does not. Samples can still be
    added and changed meanwhile, unless `against_samples` is set.
    """
    series = await session.scalar(
        select(Series)
        .where(Series.id == series_id, Series.workspace_id == workspace_id)
        .with_for_update(key_share=not against_samples)
    )
    if series is None:
        raise SeriesNotFoundError
    # A query of its own: one that waited for the lock would still see the old roles.
    role = await find_series_role(session, actor_id, workspace_id, series_id)
    if role is None:
        raise SeriesNotFoundError
    if not may(role, action):
        raise NotAllowedError
    if version is not None and series.version != version:
        raise EditConflictError
    return series


async def _load_parameters(
    session: AsyncSession, condition: ColumnElement[bool]
) -> list[ParameterDetails]:
    value_count = (
        select(func.count())
        .where(SampleParameterValue.parameter_id == SeriesParameter.id)
        .scalar_subquery()
    )
    query = (
        select(SeriesParameter, Quantity.code, Unit.symbol, value_count)
        .join(Unit, Unit.id == SeriesParameter.unit_id)
        .join(Quantity, Quantity.id == Unit.quantity_id)
        .where(condition)
        .order_by(SeriesParameter.id)
    )
    return [ParameterDetails(*row) for row in await session.execute(query)]


async def _find_parameter(
    session: AsyncSession, series_id: UUID, parameter_id: UUID
) -> ParameterDetails:
    found = await _load_parameters(
        session,
        and_(SeriesParameter.id == parameter_id, SeriesParameter.series_id == series_id),
    )
    if not found:
        raise ParameterNotFoundError
    return found[0]


async def _insert_parameter(session: AsyncSession, series_id: UUID, new: NewParameter) -> Change:
    unit = await find_unit(session, new.quantity, new.unit)
    parameter = SeriesParameter(series_id=series_id, name=new.name, unit_id=unit.id)
    session.add(parameter)
    # At once: the order of the ids is the order of the parameters.
    await session.flush()
    # The symbol of the row, not the typed one, which can have a Greek letter instead of a sign.
    details = ParameterDetails(parameter, new.quantity, unit.symbol, 0)
    return Change(kind="series_parameter", id=parameter.id, old=None, new=details.state())


async def _load_steps(session: AsyncSession, series_ids: Sequence[UUID]) -> list[StepDetails]:
    required = defaultdict(list)
    for requirement in await session.scalars(
        select(StepRequirement)
        .where(StepRequirement.series_id.in_(series_ids))
        .order_by(StepRequirement.id)
    ):
        required[requirement.step_id].append(requirement.required_step_id)
    steps = await session.scalars(
        select(SeriesStep)
        .where(SeriesStep.series_id.in_(series_ids))
        .order_by(SeriesStep.position, SeriesStep.id)
    )
    return [StepDetails(step, required[step.id]) for step in steps]


async def _insert_steps(
    session: AsyncSession, series_id: UUID, steps: Sequence[PlannedStep]
) -> list[Change]:
    rows = [
        SeriesStep(
            series_id=series_id,
            step_type_id=step.step_type_id,
            name=step.name,
            done_on=step.done_on,
            position=position,
            is_optional=step.is_optional,
        )
        for position, step in enumerate(steps)
    ]
    session.add_all(rows)
    await session.flush()
    requirements = [
        StepRequirement(series_id=series_id, step_id=row.id, required_step_id=rows[place].id)
        for row, step in zip(rows, steps, strict=True)
        for place in sorted(step.required_steps)
    ]
    session.add_all(requirements)
    await session.flush()
    return [
        *(_added("series_step", row, STEP_FIELDS) for row in rows),
        *(_added("step_requirement", item, REQUIREMENT_FIELDS) for item in requirements),
    ]


def _added(kind: str, row: SeriesStep | StepRequirement, fields: Sequence[str]) -> Change:
    return Change(
        kind=kind, id=row.id, old=None, new={field: getattr(row, field) for field in fields}
    )


async def _check_name_is_free(session: AsyncSession, series_id: UUID, name: str) -> None:
    """Call it after `lock_series()`, so that nobody takes the name in between."""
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
