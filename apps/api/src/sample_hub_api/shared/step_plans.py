"""Lists of steps that a person puts together, for a series or for a template."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.step_types import is_usable_in
from sample_hub_api.shared.db.steps import DoneOn, StepType
from sample_hub_api.shared.schemas import NameText

# Far above real use. Every list of series or of templates holds all of them.
MAX_STEPS = 50


class NewStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_type_id: Annotated[
        UUID,
        Field(
            description="A type from `/step-types` of the workspace. Any other is refused, and the "
            "detail of the error has the code `unknown_step_type`."
        ),
    ]
    name: Annotated[
        NameText,
        Field(
            description="What the step is called in the series. Two steps with the same name, "
            "whatever the letter case, are refused with `repeated_step`."
        ),
    ]
    done_on: DoneOn
    is_optional: Annotated[bool, Field(description="Does not count in the percentage.")]
    required_steps: Annotated[
        set[Annotated[int, Field(ge=0)]],
        Field(
            description="The steps that have to be done before this one, by their place in the "
            "list, counted from 0."
        ),
    ]


def check_required_steps_exist[Step: NewStep](steps: list[Step]) -> list[Step]:
    if any(place >= len(steps) for step in steps for place in step.required_steps):
        raise PydanticCustomError("unknown_step", "A step waits for one that is not in the list")
    return steps


def check_no_circle[Step: NewStep](steps: list[Step]) -> list[Step]:
    """After `check_required_steps_exist()`."""
    if _has_circle(steps):
        raise PydanticCustomError("circular_steps", "Steps wait for each other in a circle")
    return steps


def _has_circle(steps: Sequence[NewStep]) -> bool:
    waiting = dict(enumerate(steps))
    while free := [
        place for place, step in waiting.items() if not step.required_steps & waiting.keys()
    ]:
        for place in free:
            del waiting[place]
    return bool(waiting)


@dataclass(frozen=True, slots=True, kw_only=True)
class PlannedStep:
    """`required_steps` are places in the list of steps, counted from 0."""

    step_type_id: UUID
    name: str
    done_on: DoneOn
    is_optional: bool
    required_steps: Collection[int]


class UnknownStepTypesError(Exception):
    """`indexes` says which steps have a type that the workspace cannot use."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


class RepeatedStepsError(Exception):
    """`indexes` says which steps have the name of an earlier one."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


async def check_types_and_names(
    session: AsyncSession, workspace_id: UUID, steps: Sequence[PlannedStep]
) -> None:
    if not steps:
        return
    type_ids = {step.step_type_id for step in steps}
    usable = set(
        await session.scalars(
            select(StepType.id).where(StepType.id.in_(type_ids), is_usable_in(workspace_id))
        )
    )
    unknown = [index for index, step in enumerate(steps) if step.step_type_id not in usable]
    if unknown:
        raise UnknownStepTypesError(unknown)
    # The database says which names are the same, because its index decides about them.
    names = (await session.execute(select(*(func.lower(step.name) for step in steps)))).one()
    repeated = [index for index, name in enumerate(names) if name in names[:index]]
    if repeated:
        raise RepeatedStepsError(repeated)
