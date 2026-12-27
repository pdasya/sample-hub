"""Requests and responses about step types and step templates."""

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError

from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult
from sample_hub_api.shared.schemas import NameText, ResponseModel
from sample_hub_api.shared.step_plans import (
    MAX_STEPS,
    NewStep,
    check_no_circle,
    check_required_steps_exist,
)


class StepTypeSummary(ResponseModel):
    """`code` is the permanent name of a built-in type and null for a type of the workspace.

    `result` is what a step needs before it can be confirmed as done, `check` for nothing but the
    confirmation. `quantity` and `unit` are set exactly for the result `number`, as in
    `/api/quantities`. `done_on` is only the usual one, and a step can have another.
    """

    id: UUID
    code: str | None
    name: str
    kind: StepKind
    result: StepResult
    quantity: str | None
    unit: str | None
    done_on: DoneOn


class TemplateStepSummary(ResponseModel):
    """`required_step_ids` are the steps of the template that have to be done before this one.

    A new series gets an extra step only if a person adds its type. A change of the steps gives all
    of them a new `id`.
    """

    id: UUID
    step_type_id: UUID
    name: str
    done_on: DoneOn
    is_optional: bool
    is_extra: bool
    required_step_ids: list[UUID]


class StepTemplateSummary(ResponseModel):
    """`steps` are in their order, the extra ones included. The default template is the one to
    choose in a form at first. A workspace can have none.

    `can_edit` says whether this person may change and delete the template. `version` goes up with
    every change, also of a step.
    """

    id: UUID
    name: str
    is_default: bool
    steps: list[TemplateStepSummary]
    version: int
    can_edit: bool


class NewTemplateStep(NewStep):
    is_extra: Annotated[
        bool,
        Field(description="A new series gets the step only if a person adds its type."),
    ]


def _check_extra_steps(steps: list[NewTemplateStep]) -> list[NewTemplateStep]:
    if any(
        steps[place].is_extra
        for step in steps
        if not step.is_extra
        for place in step.required_steps
    ):
        raise PydanticCustomError(
            "waits_for_extra_step", "A step waits for an extra one, but is no extra step itself"
        )
    extra_types = [step.step_type_id for step in steps if step.is_extra]
    if len(set(extra_types)) < len(extra_types):
        raise PydanticCustomError("repeated_extra_step", "Two extra steps have the same type")
    return steps


class NewStepTemplate(BaseModel):
    """A list of steps is also refused with one of these codes:

    - `unknown_step`: a step waits for one that is not in the list.
    - `waits_for_extra_step`: a step that every new series gets waits for an extra one.
    - `repeated_extra_step`: two extra steps have the same type.
    - `circular_steps`: steps wait for each other, so none of them could ever start.
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        NameText,
        Field(description="Unique in the workspace, whatever the letter case."),
    ]
    is_default: Annotated[
        bool, Field(description="If true, the template that was the default one no longer is.")
    ]
    steps: Annotated[
        list[NewTemplateStep],
        Field(
            min_length=1,
            max_length=MAX_STEPS,
            description="In the order of the columns, which says nothing about what has to be "
            "done first.",
        ),
        AfterValidator(check_required_steps_exist),
        AfterValidator(_check_extra_steps),
        AfterValidator(check_no_circle),
    ]


class StepTemplateChange(NewStepTemplate):
    """`version` is the one of the template that the change was made for."""

    version: int
