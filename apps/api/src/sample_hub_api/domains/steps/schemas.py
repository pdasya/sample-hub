"""Responses about step types and step templates."""

from uuid import UUID

from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult
from sample_hub_api.shared.schemas import ResponseModel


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

    A new series gets an extra step only if a person adds its type.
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
    choose in a form at first.
    """

    id: UUID
    code: str
    name: str
    is_default: bool
    steps: list[TemplateStepSummary]
