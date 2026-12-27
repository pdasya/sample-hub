"""Routes for the series of a workspace and their parameters."""

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from fastapi.exceptions import RequestValidationError

from sample_hub_api.domains.series import access as series_access
from sample_hub_api.domains.series import cell as series_cell
from sample_hub_api.domains.series import matrix as series_matrix
from sample_hub_api.domains.series import samples as series_samples
from sample_hub_api.domains.series import service
from sample_hub_api.domains.series.schemas import (
    MAX_FIRST_NUMBER,
    AddedParameter,
    CompletionSummary,
    CreatedSampleSummary,
    FirstSamples,
    GroupAccessChange,
    LabelPatternText,
    MatrixCellDetails,
    MatrixSampleSummary,
    MatrixStepSummary,
    NewParameter,
    NewSamples,
    NewSeries,
    ParameterRenaming,
    SeriesChange,
    SeriesMatrix,
    SeriesMemberSummary,
    SeriesOwner,
    SeriesParameterSummary,
    SeriesRoleChange,
    SeriesStepSummary,
    SeriesSummary,
    split_label_pattern,
)
from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.steps import DoneOn
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.errors import ApiError, ErrorDetail
from sample_hub_api.shared.http.series import EditableSeries, ManagedSeries, OpenSeries
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.steps import step_refusals
from sample_hub_api.shared.http.workspace import EditableWorkspace, OpenWorkspace
from sample_hub_api.shared.quantities import UnitMismatchError
from sample_hub_api.shared.step_plans import PlannedStep

router = APIRouter(prefix="/workspaces/{workspace_id}/series", tags=["series"])
labels_router = APIRouter(prefix="/workspaces/{workspace_id}/taken-sample-labels", tags=["series"])


@labels_router.get("")
async def list_taken_sample_labels(
    access: EditableWorkspace,
    session: DatabaseSession,
    label_pattern: Annotated[
        LabelPatternText, Query(description="As in the request that creates the samples.")
    ],
    count: Annotated[int, Query(ge=1, le=series_samples.MAX_NEW_SAMPLES)],
    first_number: Annotated[int, Query(ge=0, le=MAX_FIRST_NUMBER)] = 1,
) -> list[str]:
    """Which of `count` new sample IDs, numbered from `first_number` on, samples of the workspace
    already have, whatever the letter case. They can belong to a series that this person does not
    see. For showing them before saving: someone else can still take another one until then.
    """
    pattern = split_label_pattern(label_pattern)
    labels = [pattern.label(number) for number in range(first_number, first_number + count)]
    return await series_samples.find_taken_labels(session, access.workspace.id, labels)


@router.get("")
async def list_series(
    access: OpenWorkspace, account: SignedInAccount, session: DatabaseSession
) -> list[SeriesSummary]:
    """The series of the workspace that this person may see, the newest first."""
    return [
        _summary(details, access.workspace)
        for details in await service.list_series(session, account.id, access.workspace.id)
    ]


@router.post("", status_code=HTTPStatus.CREATED)
async def create_series(
    body: NewSeries, access: EditableWorkspace, actor: SignedInAccount, session: DatabaseSession
) -> SeriesSummary:
    """The person who creates a series is its owner. Every member of the workspace sees it, and
    nobody else changes it, until the owner decides otherwise. Names of series can repeat.

    Its first samples can be created with it. If one of them cannot, the series is not created
    either, as with 409 and `labels_taken` if samples of the workspace have some of the IDs.
    """
    with _refusals(), step_refusals(), _sample_refusals("samples"):
        series_id = await series_samples.create_series(
            session,
            actor.id,
            access.workspace.id,
            service.NewSeries(
                name=body.name,
                formula=body.formula,
                parameters=[_new_parameter(parameter) for parameter in body.parameters],
                steps=[
                    PlannedStep(
                        step_type_id=step.step_type_id,
                        name=step.name,
                        done_on=step.done_on,
                        is_optional=step.is_optional,
                        required_steps=step.required_steps,
                    )
                    for step in body.steps
                ],
            ),
            None if body.samples is None else _first_samples(body.samples),
        )
        return await _load(session, actor, access.workspace, series_id)


@router.get("/{series_id}")
async def get_series(
    access: OpenSeries, account: SignedInAccount, session: DatabaseSession
) -> SeriesSummary:
    """404 with `not_found` also for a series that is closed to this person."""
    with _refusals():
        return await _load(session, account, access.workspace, access.series_id)


@router.get("/{series_id}/matrix")
async def get_series_matrix(
    access: OpenSeries, account: SignedInAccount, session: DatabaseSession
) -> SeriesMatrix:
    """The whole series at once, for the matrix, the grid and the export: every sample with its
    status at every step, and the percentages of the samples, the steps and the series.
    """
    with _refusals():
        matrix = await series_matrix.load_matrix(
            session, account.id, access.workspace.id, access.series_id
        )
    return SeriesMatrix(
        series=_summary(matrix.series, access.workspace),
        completion=CompletionSummary.of(matrix.completion),
        steps=[
            MatrixStepSummary(id=step.id, completion=CompletionSummary.of(step.completion))
            for step in matrix.steps
        ],
        samples=[MatrixSampleSummary.of(row) for row in matrix.rows],
    )


@router.get("/{series_id}/samples/{sample_id}/steps/{step_id}")
async def get_matrix_cell(
    sample_id: UUID,
    step_id: UUID,
    access: OpenSeries,
    account: SignedInAccount,
    session: DatabaseSession,
) -> MatrixCellDetails:
    """One cell of the matrix with everything that was done in it, for each piece separately. 404
    also for a hidden step, which the matrix does not have.
    """
    try:
        cell = await series_cell.load_cell(
            session, account.id, access.series_id, sample_id, step_id
        )
    except series_cell.CellNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such sample or step") from error
    return MatrixCellDetails.of(cell)


@router.patch("/{series_id}")
async def change_series(
    body: SeriesChange,
    access: EditableSeries,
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
            access.series_id,
            name=body.name,
            formula=body.formula,
            version=body.version,
        )
        return await _load(session, actor, access.workspace, access.series_id)


@router.post("/{series_id}/parameters", status_code=HTTPStatus.CREATED)
async def add_series_parameter(
    body: AddedParameter,
    access: EditableSeries,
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
            access.series_id,
            _new_parameter(body),
            version=body.version,
        )
        return await _load(session, actor, access.workspace, access.series_id)


@router.patch("/{series_id}/parameters/{parameter_id}")
async def rename_series_parameter(
    parameter_id: UUID,
    body: ParameterRenaming,
    access: EditableSeries,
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
            access.series_id,
            parameter_id,
            name=body.name,
            version=body.version,
        )
        return await _load(session, actor, access.workspace, access.series_id)


@router.delete("/{series_id}/parameters/{parameter_id}")
async def remove_series_parameter(
    parameter_id: UUID,
    version: int,
    access: EditableSeries,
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
            access.series_id,
            parameter_id,
            version=version,
            value_count=value_count,
        )
        return await _load(session, actor, access.workspace, access.series_id)


@router.post("/{series_id}/samples", status_code=HTTPStatus.CREATED)
async def create_samples(
    body: NewSamples,
    access: EditableSeries,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> list[CreatedSampleSummary]:
    """Creates all samples of the grid or none, and answers in the order of their numbers. The same
    combination can be created again in another request, for a repeated synthesis. 409 with
    `labels_taken` if samples of the workspace have some of the IDs, whatever the letter case. They
    can belong to a series that this person does not see. 409 with `edit_conflict` as above.
    """
    with _refusals(), _sample_refusals():
        created = await series_samples.create_samples(
            session,
            actor.id,
            access.workspace.id,
            access.series_id,
            parameters=[
                series_samples.GridParameter(
                    parameter.parameter_id, [Decimal(value) for value in parameter.values]
                )
                for parameter in body.parameters
            ],
            left_out={tuple(indexes) for indexes in body.left_out},
            label_pattern=body.split_label_pattern(),
            first_number=body.first_number,
            copy_from_sample_id=body.copy_from_sample_id,
            version=body.version,
        )
        return [CreatedSampleSummary.of(sample) for sample in created]


@router.patch("/{series_id}/access")
async def change_series_access(
    body: GroupAccessChange,
    access: ManagedSeries,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> SeriesSummary:
    """Opens the series to the members of the workspace, or closes it to all who have no role of
    their own in it. Only for the owner of the series. 409 with `edit_conflict` as above.
    """
    with _refusals():
        await series_access.change_group_access(
            session,
            actor.id,
            access.workspace.id,
            access.series_id,
            group_access=body.group_access,
            version=body.version,
        )
        return await _load(session, actor, access.workspace, access.series_id)


@router.get("/{series_id}/members")
async def list_series_members(
    access: OpenSeries, session: DatabaseSession
) -> list[SeriesMemberSummary]:
    """Every member of the workspace by name, with their access to the series and where it comes
    from. Closing the series takes it from those without a `direct_role`.
    """
    return [
        SeriesMemberSummary(
            account_id=account_id,
            name=name,
            email=email,
            role=_role(role),
            direct_role=_role(direct_role),
            group_role=_role(group_role),
        )
        for account_id, name, email, role, direct_role, group_role in (
            await series_access.list_members(session, access.series_id)
        )
    ]


@router.put("/{series_id}/members/{account_id}", status_code=HTTPStatus.NO_CONTENT)
async def set_series_role(
    account_id: UUID,
    body: SeriesRoleChange,
    access: ManagedSeries,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> None:
    """Gives a member of the workspace a role in the series, or changes it. Only for the owner of
    the series, whose own role cannot change. 409 with `edit_conflict` if the person has
    another role by now than `previous_role`.
    """
    with _role_refusals():
        await series_access.set_role(
            session,
            actor.id,
            access.workspace.id,
            access.series_id,
            account_id,
            role=body.role,
            previous_role=body.previous_role,
        )


@router.delete("/{series_id}/members/{account_id}", status_code=HTTPStatus.NO_CONTENT)
async def remove_series_role(
    account_id: UUID, access: ManagedSeries, actor: SignedInAccount, session: DatabaseSession
) -> None:
    """The person keeps what the series allows to every member of the workspace. Only for the owner
    of the series.
    """
    with _role_refusals():
        await series_access.remove_role(
            session, actor.id, access.workspace.id, access.series_id, account_id
        )


def _role(role: str | None) -> Role | None:
    return Role(role) if role else None


async def _load(
    session: DatabaseSession, account: Account, workspace: Workspace, series_id: UUID
) -> SeriesSummary:
    return _summary(
        await service.get_series(session, account.id, workspace.id, series_id), workspace
    )


def _summary(details: service.SeriesDetails, workspace: Workspace) -> SeriesSummary:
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
        group_access=series.group_access,
        version=series.version,
        can_edit=may(details.role, Action.EDIT),
        can_manage=not workspace.is_personal and may(details.role, Action.MANAGE),
    )


def _new_parameter(body: NewParameter) -> service.NewParameter:
    return service.NewParameter(name=body.name, quantity=body.quantity, unit=body.unit)


def _first_samples(samples: FirstSamples) -> series_samples.FirstSamples:
    return series_samples.FirstSamples(
        values=[
            (parameter.parameter, [Decimal(value) for value in parameter.values])
            for parameter in samples.parameters
        ],
        left_out={tuple(indexes) for indexes in samples.left_out},
        label_pattern=samples.split_label_pattern(),
        first_number=samples.first_number,
    )


def _wrong_fields(
    code: str, message: str, *places: tuple[str | int, ...]
) -> RequestValidationError:
    """Points at each place in the body, like any other wrong field of the request."""
    return RequestValidationError(
        [{"type": code, "loc": ("body", *place), "msg": message} for place in places]
    )


def _unit_mismatch(*parents: tuple[str | int, ...]) -> RequestValidationError:
    return _wrong_fields(
        "unit_mismatch",
        "There is no such quantity, or it is not measured in this unit",
        *((*parent, "unit") for parent in parents),
    )


@contextmanager
def _sample_refusals(*parents: str | int) -> Iterator[None]:
    """`parents` lead to the samples in the body."""
    try:
        yield
    except series_samples.UnknownParametersError as error:
        raise _wrong_fields(
            "unknown_parameter",
            "The series has no such parameter",
            *((*parents, "parameters", index, "parameter_id") for index in error.indexes),
        ) from error
    except series_samples.ValueRangeError as error:
        raise _wrong_fields(
            "value_out_of_range",
            "The value is too large or too small",
            *((*parents, "parameters", index, "values", value) for index, value in error.places),
        ) from error
    except series_samples.SourceSampleNotFoundError as error:
        raise _wrong_fields(
            "unknown_sample", "There is no such sample", ("copy_from_sample_id",)
        ) from error
    except series_samples.LabelsTakenError as error:
        raise ApiError(
            HTTPStatus.CONFLICT,
            "labels_taken",
            "Samples of the workspace have these IDs",
            details=[
                ErrorDetail(
                    location=["body", *parents, "label_pattern"],
                    code="label_taken",
                    message="A sample has this ID",
                    label=label,
                )
                for label in error.labels
            ],
        ) from error


@contextmanager
def _role_refusals() -> Iterator[None]:
    with _refusals():
        try:
            yield
        except series_access.MemberNotFoundError as error:
            raise HTTPException(HTTPStatus.NOT_FOUND, "No such member") from error
        except series_access.OwnerRoleError as error:
            raise HTTPException(
                HTTPStatus.FORBIDDEN, "The owner of a series keeps their role"
            ) from error


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except service.SeriesNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such series") from error
    except service.ParameterNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such parameter") from error
    except service.NotAllowedError as error:
        raise HTTPException(HTTPStatus.FORBIDDEN, "The role does not allow this") from error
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
