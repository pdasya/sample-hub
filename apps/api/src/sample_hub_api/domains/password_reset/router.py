"""Routes for resetting a forgotten password. They work without a session."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.exceptions import RequestValidationError

from sample_hub_api.domains.password_reset import service
from sample_hub_api.domains.password_reset.schemas import (
    NewPassword,
    PasswordResetRequest,
    PasswordResetStarted,
)
from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.auth.codes import CodeExpiredError, WrongCodeError
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.codes import refused_code
from sample_hub_api.shared.http.mailer import RequestMailer
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import (
    CurrentAccount,
    SessionCookie,
    SessionToken,
    get_session_cookie,
    too_many_attempts,
)

router = APIRouter(prefix="/password-resets", tags=["password-reset"])


@router.post("", status_code=HTTPStatus.ACCEPTED)
async def start_password_reset(
    request: PasswordResetRequest,
    session: DatabaseSession,
    mailer: RequestMailer,
) -> PasswordResetStarted:
    """Sends an email with a code of 6 digits, if the address has an account.

    An account without a password gets an email that says how it signs in. The answer is the same
    if there is no account; then no email is sent. A new code is one more request here. After 5
    emails to one address within an hour, the ones of signing up and of signing in with another
    service included: 429 with `too_many_attempts`. After 10 wrong codes for one address within a
    day no code works for it, so none is sent: 429 with `too_many_codes`, also without an account.
    """
    try:
        reset_id, email = await service.start_password_reset(session, request.email)
    except TooManyAttemptsError as error:
        raise _too_many(error) from error
    if email is not None:
        mailer.send_soon(email)
    return PasswordResetStarted(id=reset_id)


@router.post("/{reset_id}/password")
async def finish_password_reset(
    reset_id: UUID,
    body: NewPassword,
    response: Response,
    session: DatabaseSession,
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> CurrentAccount:
    """Sets the new password, ends all sessions of the account and signs in to it.

    Other services such as Google are disconnected, and can be connected again afterwards.

    A code works for 15 minutes. A wrong one: 400 with `wrong_code`. After 5 wrong ones, and for a
    code that is too old or used: 410 with `code_expired`. From the 10th wrong one for one
    address within a day: 429 with `too_many_codes`, also for the right code. A password against the
    rules does not count as an attempt: 422, and `details` has the code `weak_password`, or
    `known_password` if it is on the list of common and leaked passwords.
    """
    try:
        account, token = await service.finish_password_reset(
            session,
            reset_id,
            body.code,
            body.password.get_secret_value(),
            previous_token=previous_token,
        )
    except service.WeakPasswordError as error:
        raise RequestValidationError(
            [
                {
                    "type": error.weakness.value,
                    "loc": ("body", "password"),
                    "msg": "The password does not follow the rules",
                }
            ]
        ) from error
    except (WrongCodeError, CodeExpiredError) as error:
        raise refused_code(error) from error
    except TooManyAttemptsError as error:
        raise _too_many(error) from error
    cookie.set(response, token)
    return CurrentAccount.model_validate(account)


def _too_many(error: TooManyAttemptsError) -> ApiError:
    is_about_codes = error.limit is service.CODES_LIMIT
    return too_many_attempts(error, "too_many_codes" if is_about_codes else "too_many_attempts")
