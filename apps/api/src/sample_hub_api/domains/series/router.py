"""Routes for the series of a workspace and their parameters."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.exceptions import RequestValidationError

from sample_hub_api.domains.series import service
from sample_hub_api.domains.series.schemas import (
    AddedParameter,
    NewParameter,
    NewSeries,
    ParameterRenaming,
    SeriesChange,
    SeriesOwner,
    SeriesParameterSummary,
    SeriesStepSummary,
    SeriesSummary,
)
from sample_hub_api.shared.access.roles import Action, may
from sample_hub_api.shared.access.workspaces import WorkspaceAccess
from sample_hub_api.shared.db.steps import DoneOn
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.workspace import EditableWorkspace, OpenWorkspace
from sample_hub_api.shared.quantities import UnitMismatchError

router = APIRouter(prefix="/workspaces/{workspace_id}/series", tags=["series"])


@router.get("")
async def list_series(access: OpenWorkspace, session: DatabaseSession) -> list[SeriesSummary]:
    """All series of the workspace, the newest first."""
    return [
        _summary(details, access)
        for details in await service.list_series(session, access.workspace.id)
    ]


@router.post("", status_code=HTTPStatus.CREATED)
async def create_series(
    body: NewSeries, access: EditableWorkspace, actor: SignedInAccount, session: DatabaseSession
) -> SeriesSummary:
    """The person who creates a series is its owner. Names of series can repeat."""
    with _refusals():
        series_id = await service.create_series(
            session,
            actor.id,
            access.workspace.id,
            name=body.name,
            formula=body.formula,
            parameters=[_new_parameter(parameter) for parameter in body.parameters],
            step_template_id=body.step_template_id,
            added_step_type_ids=body.added_step_type_ids,
        )
        return await _load(session, access, series_id)


@router.get("/{series_id}")
async def get_series(
    series_id: UUID, access: OpenWorkspace, session: DatabaseSession
) -> SeriesSummary:
    with _refusals():
        return await _load(session, access, series_id)


@router.patch("/{series_id}")
async def change_series(
    series_id: UUID,
    body: SeriesChange,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> SeriesSummary:
    """Replaces the name and the formula. 409 with `edit_conflict` if the series or one of its
    parameters was changed after it was loaded.
    """
    with _refusals():
        await service.change_series(
            session,
            actor.id,
            access.workspace.id,
            series_id,
            name=body.name,
            formula=body.formula,
            version=body.version,
        )
        return await _load(session, access, series_id)


@router.post("/{series_id}/parameters", status_code=HTTPStatus.CREATED)
async def add_series_parameter(
    series_id: UUID,
    body: AddedParameter,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> SeriesSummary:
    """The samples that exist have no value for it yet. 409 with `name_taken`,
    `too_many_parameters` or `edit_conflict`.
    """
    with _refusals():
        await service.add_parameter(
            session,
            actor.id,
            access.workspace.id,
            series_id,
            _new_parameter(body),
            version=body.version,
        )
        return await _load(session, access, series_id)


@router.patch("/{series_id}/parameters/{parameter_id}")
async def rename_series_parameter(
    series_id: UUID,
    parameter_id: UUID,
    body: ParameterRenaming,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> SeriesSummary:
    """Only the name can change: another unit would change what every value means. A parameter with
    a wrong unit is removed and added again. 409 with `name_taken` or `edit_conflict`.
    """
    with _refusals():
        await service.rename_parameter(
            session,
            actor.id,
            access.workspace.id,
            series_id,
            parameter_id,
            name=body.name,
            version=body.version,
        )
        return await _load(session, access, series_id)


@router.delete("/{series_id}/parameters/{parameter_id}")
async def remove_series_parameter(
    series_id: UUID,
    parameter_id: UUID,
    version: int,
    access: EditableWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
    value_count: int = 0,
) -> SeriesSummary:
    """`version` is the one of the series, and `value_count` the number of values that the person
    agreed to remove with the parameter. If there are more or fewer by now, nothing is removed and
    the answer is 409 with `parameter_has_values`. The event log keeps removed values. 409
    with `edit_conflict` as above.
    """
    with _refusals():
        await service.remove_parameter(
            session,
            actor.id,
            access.workspace.id,
            series_id,
            parameter_id,
            version=version,
            value_count=value_count,
        )
        return await _load(session, access, series_id)


async def _load(
    session: DatabaseSession, access: WorkspaceAccess, series_id: UUID
) -> SeriesSummary:
    return _summary(await service.get_series(session, access.workspace.id, series_id), access)


def _summary(details: service.SeriesDetails, access: WorkspaceAccess) -> SeriesSummary:
    series = details.series
    return SeriesSummary(
        id=series.id,
        name=series.name,
        formula=series.formula,
        owner=SeriesOwner(account_id=series.owner_id, name=details.owner_name),
        parameters=[
            SeriesParameterSummary(
                id=item.parameter.id,
                name=item.parameter.name,
                quantity=item.quantity,
                unit=item.unit,
                value_count=item.value_count,
            )
            for item in details.parameters
        ],
        steps=[
            SeriesStepSummary(
                id=item.step.id,
                step_type_id=item.step.step_type_id,
                name=item.step.name,
                done_on=DoneOn(item.step.done_on),
                is_optional=item.step.is_optional,
                is_hidden=item.step.is_hidden,
                required_step_ids=list(item.required_step_ids),
            )
            for item in details.steps
        ],
        version=series.version,
        can_edit=may(access.role, Action.EDIT),
    )


def _new_parameter(body: NewParameter) -> service.NewParameter:
    return service.NewParameter(name=body.name, quantity=body.quantity, unit=body.unit)


def _unit_mismatch(*parents: tuple[str | int, ...]) -> RequestValidationError:
    """Points at the unit of each wrong parameter, like any other wrong field of the request."""
    return RequestValidationError(
        [
            {
                "type": "unit_mismatch",
                "loc": ("body", *parent, "unit"),
                "msg": "There is no such quantity, or it is not measured in this unit",
            }
            for parent in parents
        ]
    )


def _wrong_added_steps(error: service.AddedStepsError) -> RequestValidationError:
    messages = {
        "unknown_step_type": "There is no such step type in this workspace",
        "repeated_step": "The series already has a step with this name",
    }
    return RequestValidationError(
        [
            {
                "type": problem,
                "loc": ("body", "added_step_type_ids", index),
                "msg": messages[problem],
            }
            for index, problem in error.problems.items()
        ]
    )


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except service.SeriesNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such series") from error
    except service.ParameterNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such parameter") from error
    except service.EditConflictError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "edit_conflict", "Someone else changed this in the meantime"
        ) from error
    except service.NameTakenError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "name_taken", "Another parameter has this name"
        ) from error
    except service.ParameterUnitsError as error:
        raise _unit_mismatch(*(("parameters", index) for index in error.indexes)) from error
    except service.StepTemplateNotFoundError as error:
        raise RequestValidationError(
            [
                {
                    "type": "unknown_step_template",
                    "loc": ("body", "step_template_id"),
                    "msg": "There is no such step template",
                }
            ]
        ) from error
    except service.AddedStepsError as error:
        raise _wrong_added_steps(error) from error
    except UnitMismatchError as error:
        raise _unit_mismatch(()) from error
    except service.TooManyParametersError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "too_many_parameters", "The series has too many parameters"
        ) from error
    except service.ParameterHasValuesError as error:
        raise ApiError(
            HTTPStatus.CONFLICT,
            "parameter_has_values",
            "The parameter has another number of values",
        ) from error
