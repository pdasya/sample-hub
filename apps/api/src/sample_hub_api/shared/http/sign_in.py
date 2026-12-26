"""Who sends a request."""

from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response
from pydantic import ConfigDict

from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.auth.sessions import SESSION_LIFETIME, find_signed_in_account
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.errors import ApiError, ErrorCode
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.schemas import ResponseModel


class CurrentAccount(ResponseModel):
    """The person who is signed in."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str


def too_many_attempts(
    error: TooManyAttemptsError, code: ErrorCode = "too_many_attempts"
) -> ApiError:
    return ApiError(
        HTTPStatus.TOO_MANY_REQUESTS,
        code,
        str(error),
        headers={"Retry-After": str(error.retry_after_s)},
    )


@dataclass(frozen=True, slots=True)
class SessionCookie:
    """The cookie with the token of the session.

    SameSite=Lax keeps it out of changing requests from other sites, but not from other subdomains
    of the same domain. Those cannot send JSON or DELETE here, because the API allows no other
    origin. A POST with a form or without a body they could send, so a route
    that acts for the signed-in person must not take one without checking the origin.
    """

    is_secure: bool

    @property
    def name(self) -> str:
        # Browsers take a `__Host-` cookie only from this very host, not from another subdomain.
        return "__Host-sample_hub_session" if self.is_secure else "sample_hub_session"

    def read(self, request: Request) -> str | None:
        return request.cookies.get(self.name)

    def set(self, response: Response, token: str) -> None:
        response.set_cookie(
            self.name,
            token,
            max_age=int(SESSION_LIFETIME.total_seconds()),
            path="/",
            secure=self.is_secure,
            httponly=True,
            samesite="lax",
        )

    def clear(self, response: Response) -> None:
        response.delete_cookie(
            self.name, path="/", secure=self.is_secure, httponly=True, samesite="lax"
        )


def get_session_cookie(request: Request) -> SessionCookie:
    cookie: SessionCookie = request.app.state.session_cookie
    return cookie


def get_session_token(
    request: Request, cookie: Annotated[SessionCookie, Depends(get_session_cookie)]
) -> str | None:
    return cookie.read(request)


SessionToken = Annotated[str | None, Depends(get_session_token)]


async def get_signed_in_account(session: DatabaseSession, token: SessionToken) -> Account:
    account = await find_signed_in_account(session, token) if token else None
    if account is None:
        raise HTTPException(HTTPStatus.UNAUTHORIZED, "Not signed in")
    return account


# As a parameter of a route it also refuses everyone who is not signed in.
SignedInAccount = Annotated[Account, Depends(get_signed_in_account)]
