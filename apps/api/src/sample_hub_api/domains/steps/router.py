"""Routes for the step types and step templates that a workspace can use."""

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from sample_hub_api.domains.steps.schemas import (
    StepTemplateSummary,
    StepTypeSummary,
    TemplateStepSummary,
)
from sample_hub_api.shared.access.step_types import is_usable_in
from sample_hub_api.shared.db.quantities import Quantity, Unit
from sample_hub_api.shared.db.step_templates import StepTemplate, TemplateStep
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.workspace import OpenWorkspace

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["steps"])


@router.get("/step-types")
async def list_step_types(access: OpenWorkspace, session: DatabaseSession) -> list[StepTypeSummary]:
    """The built-in types and those of the workspace."""
    rows = await session.execute(
        select(StepType, Quantity.code, Unit.symbol)
        .outerjoin(Unit, Unit.id == StepType.unit_id)
        .outerjoin(Quantity, Quantity.id == Unit.quantity_id)
        .where(is_usable_in(access.workspace.id))
        .order_by(StepType.id)
    )
    return [
        StepTypeSummary(
            id=step_type.id,
            code=step_type.code,
            name=step_type.name,
            kind=StepKind(step_type.kind),
            result=StepResult(step_type.result),
            quantity=quantity,
            unit=unit,
            done_on=DoneOn(step_type.done_on),
        )
        for step_type, quantity, unit in rows
    ]


@router.get("/step-templates")
async def list_step_templates(
    _: OpenWorkspace, session: DatabaseSession
) -> list[StepTemplateSummary]:
    """The sets of steps that a new series can start with. So far they are the same in every
    workspace.
    """
    templates = await session.scalars(
        select(StepTemplate)
        .options(selectinload(StepTemplate.steps).selectinload(TemplateStep.requirements))
        .order_by(StepTemplate.id)
    )
    return [
        StepTemplateSummary(
            id=template.id,
            code=template.code,
            name=template.name,
            is_default=template.is_default,
            steps=[
                TemplateStepSummary(
                    id=step.id,
                    step_type_id=step.step_type_id,
                    name=step.name,
                    done_on=DoneOn(step.done_on),
                    is_optional=step.is_optional,
                    is_extra=step.is_extra,
                    required_step_ids=[item.required_step_id for item in step.requirements],
                )
                for step in template.steps
            ],
        )
        for template in templates
    ]
