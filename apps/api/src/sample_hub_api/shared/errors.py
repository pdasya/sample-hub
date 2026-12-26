"""The one format of every error of the API, and the handlers that produce it."""

from http import HTTPStatus
from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.utils import is_body_allowed_for_status_code
from starlette.exceptions import HTTPException

from sample_hub_api.shared.schemas import ResponseModel

ErrorCode = Literal[
    "not_signed_in",
    "wrong_credentials",
    "too_many_attempts",
    "too_many_codes",
    "wrong_code",
    "code_expired",
    "forbidden",
    "not_found",
    "edit_conflict",
    "name_taken",
    "parameter_has_values",
    "too_many_parameters",
    "labels_taken",
    "last_owner",
    "already_member",
    "wrong_account",
    "invitation_ended",
    "too_many_invitations",
    "external_sign_in_ended",
    "provider_failed",
    "validation_error",
    "http_error",
    "internal_error",
]


class ErrorDetail(ResponseModel):
    """One problem in a request. `location` is the path to it, such as `["body", "label"]`.

    `position` says where in a text the problem starts, for a problem that has such a place. It
    counts the characters from 0, without the spaces around the text. `label` is the sample ID that
    the problem is about, for a problem with one.
    """

    location: list[str | int]
    code: str
    message: str
    position: int | None = None
    label: str | None = None


class ErrorResponse(ResponseModel):
    """The web app chooses its text by `code`. `message` is English text for developers.

    - `not_signed_in`: the request needs a session, and there is none or it has ended.
    - `wrong_credentials`: the address or the password is wrong. It is not said which.
    - `too_many_attempts`: refused for now. The header `Retry-After` says for how many seconds.
    - `too_many_codes`: too many wrong codes were entered for this address, so none works for now.
      `Retry-After` as above.
    - `wrong_code`: the code from the email is wrong and can be entered again.
    - `code_expired`: no code works any more: it is too old, was used, or was entered wrongly too
      often. A new one can be requested.
    - `forbidden`: the record is visible, but this person may not change it.
    - `not_found`: the record does not exist, or this person may not see it.
    - `edit_conflict`: someone else changed the record after it was loaded.
    - `name_taken`: another parameter of the series, or another step template of the workspace, has
      this name.
    - `parameter_has_values`: samples have values for the parameter, and not as many as the request
      agreed to remove.
    - `too_many_parameters`: the series has as many parameters as it can have.
    - `labels_taken`: samples of the workspace already have some of the new IDs. `details` has one
      entry for each, with its `label`.
    - `last_owner`: the workspace would be left without an owner. Someone else has to become one
      first.
    - `already_member`: the invited address belongs to a member of the workspace.
    - `wrong_account`: the invitation is for another address than the one of this account.
    - `invitation_ended`: it was answered, revoked, replaced by a newer one, or has expired.
    - `too_many_invitations`: this person has invited too many people for now. `Retry-After` as
      above.
    - `external_sign_in_ended`: signing in with another service cannot go on: it was finished, is
      too old, or belongs to another browser. The person starts again.
    - `provider_failed`: the other service, such as Google, did not confirm who the person is, or
      did not answer.
    - `validation_error`: `details` lists what is wrong in the request.
    """

    code: ErrorCode
    message: str
    details: list[ErrorDetail]


# As the default response it also replaces FastAPI's own 422, which has another format.
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    "default": {"model": ErrorResponse, "description": "Any error"}
}

_CODES: dict[int, ErrorCode] = {
    HTTPStatus.UNAUTHORIZED: "not_signed_in",
    HTTPStatus.FORBIDDEN: "forbidden",
    HTTPStatus.NOT_FOUND: "not_found",
}


class ApiError(Exception):
    """An error that a route reports with its own code, such as 409 with `edit_conflict`."""

    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        *,
        details: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code: ErrorCode = code
        self.message = message
        self.details = details
        self.headers = headers


def _error_response(
    status_code: int,
    code: ErrorCode,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(code=code, message=message, details=details or [])
    return JSONResponse(body.model_dump(mode="json"), status_code=status_code, headers=headers)


def _handle_api_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ApiError)
    return _error_response(
        error.status_code, error.code, error.message, error.details, error.headers
    )


def _handle_http_exception(_: Request, error: Exception) -> Response:
    assert isinstance(error, HTTPException)
    # A 405 must keep its Allow header.
    headers = dict(error.headers) if error.headers else None
    if not is_body_allowed_for_status_code(error.status_code):
        return Response(status_code=error.status_code, headers=headers)
    return _error_response(
        error.status_code,
        _CODES.get(error.status_code, "http_error"),
        str(error.detail),
        headers=headers,
    )


def _handle_validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    # Pydantic's `input` and `ctx` repeat submitted values, a password for example. `msg` and `loc`
    # can still quote a part, such as an unknown field name, but only to the person who sent it.
    details = [
        ErrorDetail(
            location=list(item["loc"]),
            code=item["type"],
            message=item["msg"],
            position=item.get("ctx", {}).get("position"),
        )
        for item in error.errors()
    ]
    return _error_response(
        HTTPStatus.UNPROCESSABLE_CONTENT, "validation_error", "Invalid request", details
    )


def _handle_unexpected_error(_: Request, __: Exception) -> JSONResponse:
    # Starlette raises the error again after this answer, so it still reaches the log.
    return _error_response(
        HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", "Internal server error"
    )


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(HTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
