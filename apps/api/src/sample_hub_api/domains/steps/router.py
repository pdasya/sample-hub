"""Routes for the step types and step templates that a workspace can use."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select

from sample_hub_api.domains.steps import service
from sample_hub_api.domains.steps.schemas import (
    NewStepTemplate,
    StepTemplateChange,
    StepTemplateSummary,
    StepTypeSummary,
    TemplateStepSummary,
)
from sample_hub_api.shared.access.roles import Action, may
from sample_hub_api.shared.access.step_types import is_usable_in
from sample_hub_api.shared.access.workspaces import WorkspaceAccess
from sample_hub_api.shared.db.quantities import Quantity, Unit
from sample_hub_api.shared.db.step_templates import StepTemplate
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.workspace import EditableWorkspace, OpenWorkspace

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
    access: OpenWorkspace, session: DatabaseSession
) -> list[StepTemplateSummary]:
    """The sets of steps that a new series can start with. A new workspace has "Crystals" and
    "Sintered samples", and can change or delete them like its own.
    """
    return [
        _summary(template, access)
        for template in await service.list_templates(session, access.workspace.id)
    ]


@router.post("/step-templates", status_code=HTTPStatus.CREATED)
async def create_step_template(
    body: NewStepTemplate,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> StepTemplateSummary:
    """To copy a template or the plan of a series, send its steps under a new name. 409 with
    `name_taken`, or with `edit_conflict` if someone else chose a default at the same moment.
    """
    with _refusals():
        template_id = await service.create_template(
            session, actor.id, access.workspace.id, _plan(body)
        )
        return await _load(session, access, template_id)


@router.put("/step-templates/{template_id}")
async def change_step_template(
    template_id: UUID,
    body: StepTemplateChange,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> StepTemplateSummary:
    """Replaces everything in the template. Existing series keep their steps. 409 with `name_taken`,
    or with `edit_conflict` if the template was changed after it was loaded.
    """
    with _refusals():
        await service.change_template(
            session,
            actor.id,
            access.workspace.id,
            template_id,
            _plan(body),
            version=body.version,
        )
        return await _load(session, access, template_id)


@router.delete("/step-templates/{template_id}", status_code=HTTPStatus.NO_CONTENT)
async def delete_step_template(
    template_id: UUID,
    version: int,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> None:
    """Existing series keep their steps. 409 with `edit_conflict` as above."""
    with _refusals():
        await service.delete_template(
            session, actor.id, access.workspace.id, template_id, version=version
        )


async def _load(
    session: DatabaseSession, access: WorkspaceAccess, template_id: UUID
) -> StepTemplateSummary:
    template = await service.get_template(session, access.workspace.id, template_id)
    return _summary(template, access)


def _summary(template: StepTemplate, access: WorkspaceAccess) -> StepTemplateSummary:
    return StepTemplateSummary(
        id=template.id,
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
        version=template.version,
        can_edit=may(access.role, Action.EDIT),
    )


def _plan(body: NewStepTemplate) -> service.TemplatePlan:
    return service.TemplatePlan(
        name=body.name,
        is_default=body.is_default,
        steps=[
            service.PlannedStep(
                step_type_id=step.step_type_id,
                name=step.name,
                done_on=step.done_on,
                is_optional=step.is_optional,
                is_extra=step.is_extra,
                required_steps=step.required_steps,
            )
            for step in body.steps
        ],
    )


def _wrong_steps(
    indexes: Sequence[int], field: str, code: str, message: str
) -> RequestValidationError:
    return RequestValidationError(
        [
            {"type": code, "loc": ("body", "steps", index, field), "msg": message}
            for index in indexes
        ]
    )


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except service.TemplateNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such step template") from error
    except service.EditConflictError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "edit_conflict", "Someone else changed this in the meantime"
        ) from error
    except service.NameTakenError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "name_taken", "Another step template has this name"
        ) from error
    except service.UnknownStepTypesError as error:
        raise _wrong_steps(
            error.indexes,
            "step_type_id",
            "unknown_step_type",
            "There is no such step type in this workspace",
        ) from error
    except service.RepeatedStepsError as error:
        raise _wrong_steps(
            error.indexes, "name", "repeated_step", "An earlier step has the same name"
        ) from error
