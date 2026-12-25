"""Routes for signing up. They work without a session."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response

from sample_hub_api.domains.sign_up import service
from sample_hub_api.domains.sign_up.schemas import SignUpCode, SignUpRequest, SignUpStarted
from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.email.mailer import Mailer, get_mailer
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import (
    CurrentAccount,
    SessionCookie,
    SessionToken,
    get_session_cookie,
    too_many_attempts,
)

router = APIRouter(prefix="/sign-ups", tags=["sign-up"])


@router.post("", status_code=HTTPStatus.ACCEPTED)
async def start_sign_up(
    request: SignUpRequest,
    session: DatabaseSession,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> SignUpStarted:
    """Sends an email with a code of 6 digits. The account is created when the code is entered.

    The answer is the same if the address already has an account; then the email says so and has no
    code. After 5 emails to one address within an hour: 429 with `too_many_attempts`.
    """
    try:
        sign_up_id, email = await service.start_sign_up(
            session, request.name, request.email, request.password.get_secret_value()
        )
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    mailer.send_soon(email)
    return SignUpStarted(id=sign_up_id)


@router.post("/{sign_up_id}/code", status_code=HTTPStatus.NO_CONTENT)
async def send_new_code(
    sign_up_id: UUID,
    session: DatabaseSession,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> None:
    """Sends a new code, and the old one stops working.

    A sign-up is kept for a day. After that, or once it has created its account: 404 with
    `not_found`. The limit on emails is the one of signing up.
    """
    try:
        email = await service.renew_code(session, sign_up_id)
    except service.SignUpNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such sign-up") from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    mailer.send_soon(email)


@router.post("/{sign_up_id}/confirmation", status_code=HTTPStatus.CREATED)
async def confirm_sign_up(
    sign_up_id: UUID,
    body: SignUpCode,
    response: Response,
    session: DatabaseSession,
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> CurrentAccount:
    """Creates the account and signs in to it.

    A code works for 15 minutes. A wrong one: 400 with `wrong_code`. After 5 wrong ones, and for a
    code that is too old or used: 410 with `code_expired`.
    """
    try:
        account, token = await service.confirm_sign_up(
            session, sign_up_id, body.code, previous_token=previous_token
        )
    except service.WrongCodeError as error:
        raise ApiError(HTTPStatus.BAD_REQUEST, "wrong_code", "Wrong code") from error
    except service.CodeExpiredError as error:
        raise ApiError(HTTPStatus.GONE, "code_expired", "The code no longer works") from error
    cookie.set(response, token)
    return CurrentAccount.model_validate(account)
