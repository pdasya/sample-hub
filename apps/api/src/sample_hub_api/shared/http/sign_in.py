"""Who sends a request."""

from dataclasses import dataclass
from datetime import timedelta
from http import HTTPStatus
from typing import Annotated, ClassVar
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response
from pydantic import ConfigDict

from sample_hub_api.shared.auth.attempts import TooManyAttemptsError
from sample_hub_api.shared.auth.known_browsers import (
    KNOWN_BROWSER_LIFETIME,
    MAX_ACCOUNTS_PER_BROWSER,
)
from sample_hub_api.shared.auth.sessions import SESSION_LIFETIME, find_signed_in_account
from sample_hub_api.shared.auth.tokens import BrowserTokens, SignedInTokens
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


def wrong_credentials() -> ApiError:
    return ApiError(HTTPStatus.UNAUTHORIZED, "wrong_credentials", "Wrong address or password")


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
class TokenCookie:
    """A cookie with a random token.

    SameSite=Lax keeps it out of changing requests from other sites, but not from other subdomains
    of the same domain. Those cannot send JSON or DELETE here, because the API allows no other
    origin. A POST with a form or without a body they could send, so a route
    that acts for the signed-in person must not take one without checking the origin.
    """

    is_secure: bool
    base_name: ClassVar[str]
    lifetime: ClassVar[timedelta]

    @property
    def name(self) -> str:
        # Browsers take a `__Host-` cookie only from this very host, not from another subdomain.
        return f"__Host-{self.base_name}" if self.is_secure else self.base_name

    def read(self, request: Request) -> str | None:
        return request.cookies.get(self.name)

    def set(self, response: Response, token: str) -> None:
        response.set_cookie(
            self.name,
            token,
            max_age=int(self.lifetime.total_seconds()),
            path="/",
            secure=self.is_secure,
            httponly=True,
            samesite="lax",
        )

    def clear(self, response: Response) -> None:
        response.delete_cookie(
            self.name, path="/", secure=self.is_secure, httponly=True, samesite="lax"
        )


class SessionCookie(TokenCookie):
    """The cookie with the token of the session."""

    base_name = "sample_hub_session"
    lifetime = SESSION_LIFETIME


class KnownBrowserCookie(TokenCookie):
    """The cookie of a browser that has signed in before. It stays after signing out.

    One token for each account, separated by dots, which a token never contains.
    """

    base_name = "sample_hub_known_browser"
    lifetime = KNOWN_BROWSER_LIFETIME

    def read_all(self, request: Request) -> tuple[str, ...]:
        tokens = (self.read(request) or "").split(".")
        # Anyone can send more than were ever set.
        return tuple(token for token in tokens if token)[:MAX_ACCOUNTS_PER_BROWSER]


def get_session_cookie(request: Request) -> SessionCookie:
    cookie: SessionCookie = request.app.state.session_cookie
    return cookie


def get_session_token(
    request: Request, cookie: Annotated[SessionCookie, Depends(get_session_cookie)]
) -> str | None:
    return cookie.read(request)


SessionToken = Annotated[str | None, Depends(get_session_token)]


@dataclass(frozen=True, slots=True)
class SignInCookies:
    """All cookies that signing in reads and sets, whatever the way of signing in."""

    session: SessionCookie
    known_browser: KnownBrowserCookie

    def read(self, request: Request) -> BrowserTokens:
        return BrowserTokens(
            session=self.session.read(request), known=self.known_browser.read_all(request)
        )

    def set(self, response: Response, tokens: SignedInTokens) -> None:
        self.session.set(response, tokens.session)
        self.known_browser.set(response, ".".join(tokens.known))


def get_sign_in_cookies(
    cookie: Annotated[SessionCookie, Depends(get_session_cookie)],
) -> SignInCookies:
    return SignInCookies(cookie, KnownBrowserCookie(is_secure=cookie.is_secure))


# A route that signs in takes both.
SetSignInCookies = Annotated[SignInCookies, Depends(get_sign_in_cookies)]


def get_browser_tokens(request: Request, cookies: SetSignInCookies) -> BrowserTokens:
    return cookies.read(request)


Browser = Annotated[BrowserTokens, Depends(get_browser_tokens)]


async def get_signed_in_account(session: DatabaseSession, token: SessionToken) -> Account:
    account = await find_signed_in_account(session, token) if token else None
    if account is None:
        raise HTTPException(HTTPStatus.UNAUTHORIZED, "Not signed in")
    return account


# As a parameter of a route it also refuses everyone who is not signed in.
SignedInAccount = Annotated[Account, Depends(get_signed_in_account)]
