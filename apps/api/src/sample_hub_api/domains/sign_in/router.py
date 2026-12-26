"""Routes for signing in and out. They work without a session, except the one that reads it."""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from sample_hub_api.domains.sign_in import service
from sample_hub_api.domains.sign_in.schemas import Credentials
from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.auth.credentials import WrongCredentialsError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import (
    Browser,
    CurrentAccount,
    SessionCookie,
    SessionToken,
    SetSignInCookies,
    SignedInAccount,
    get_session_cookie,
    too_many_attempts,
    wrong_credentials,
)

router = APIRouter(prefix="/session", tags=["sign-in"])


@router.post("")
async def sign_in(
    credentials: Credentials,
    response: Response,
    session: DatabaseSession,
    cookies: SetSignInCookies,
    browser: Browser,
) -> CurrentAccount:
    """Starts a session and sets its cookie.

    A wrong address and a wrong password get the same answer, 401 with `wrong_credentials`. After
    10 failed attempts with one address within 15 minutes, the answer is 429 with
    `too_many_attempts`, also for the right password and for an address without an account.
    A browser that has signed in to the account within the last year, and since its latest new
    password, is not blocked by the attempts of others: it has 10 of its own. On a shared computer
    this holds for the 10 accounts that signed in last.
    """
    try:
        account, tokens = await service.sign_in(
            session,
            credentials.email,
            credentials.password.get_secret_value(),
            browser,
        )
    except WrongCredentialsError as error:
        raise wrong_credentials() from error
    except TooManyAttemptsError as error:
        raise too_many_attempts(error) from error
    cookies.set(response, tokens)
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
