"""Routes for signing in and out. They work without a session, except the one that reads it."""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from sample_hub_api.domains.sign_in import service
from sample_hub_api.domains.sign_in.schemas import Credentials, CurrentAccount
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import (
    SessionCookie,
    SessionToken,
    SignedInAccount,
    get_session_cookie,
)

router = APIRouter(prefix="/session", tags=["sign-in"])


@router.post("")
async def sign_in(
    credentials: Credentials,
    response: Response,
    session: DatabaseSession,
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    previous_token: SessionToken,
) -> CurrentAccount:
    """Starts a session and sets its cookie.

    A wrong address and a wrong password get the same answer, 401 with `wrong_credentials`. After
    10 failed attempts with one address within 15 minutes, the answer is 429 with
    `too_many_attempts`, also for the right password and for an address without an account.
    """
    try:
        account, token = await service.sign_in(
            session,
            credentials.email,
            credentials.password.get_secret_value(),
            previous_token=previous_token,
        )
    except service.WrongCredentialsError as error:
        raise ApiError(
            HTTPStatus.UNAUTHORIZED, "wrong_credentials", "Wrong address or password"
        ) from error
    except service.TooManyAttemptsError as error:
        raise ApiError(
            HTTPStatus.TOO_MANY_REQUESTS,
            "too_many_attempts",
            str(error),
            headers={"Retry-After": str(error.retry_after_s)},
        ) from error
    cookie.set(response, token)
    return CurrentAccount.model_validate(account)


@router.get("")
async def get_current_account(account: SignedInAccount) -> CurrentAccount:
    """Says who is signed in. Without a session: 401 with `not_signed_in`."""
    return CurrentAccount.model_validate(account)


@router.delete("", status_code=HTTPStatus.NO_CONTENT)
async def sign_out(
    response: Response,
    session: DatabaseSession,
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
    token: SessionToken,
) -> None:
    """Ends the session of this browser. The answer is the same if it has already ended."""
    if token:
        await service.sign_out(session, token)
    cookie.clear(response)
