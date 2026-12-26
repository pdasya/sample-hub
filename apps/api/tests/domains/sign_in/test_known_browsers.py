"""Browsers that strangers cannot block, because they have signed in to the account before."""

from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT
from sample_hub_api.shared.auth.known_browsers import (
    KNOWN_BROWSER_LIFETIME,
    MAX_ACCOUNTS_PER_BROWSER,
)
from sample_hub_api.shared.auth.tokens import hash_token
from sample_hub_api.shared.db.accounts import KnownBrowser, SignInAttempts
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.http.sign_in import KnownBrowserCookie, SessionCookie
from tests.factories import PASSWORD, make_account_with_password

COOKIE = KnownBrowserCookie(is_secure=True).name
SESSION_COOKIE = SessionCookie(is_secure=True).name
EMAIL = "Invented.Person@example.com"
WRONG = "another-password"

SignIn = Callable[..., Awaitable[Response]]


@pytest.fixture
def sign_in(client: AsyncClient) -> SignIn:
    """Sends only the given cookie, as if each request came from a browser of its own."""

    async def send(known: str | None = None, password: str = PASSWORD, email: str = EMAIL) -> Any:
        client.cookies.clear()
        if known is not None:
            client.cookies.set(COOKIE, known)
        return await client.post("/api/session", json={"email": email, "password": password})

    return send


async def block(sign_in: SignIn, known: str | None = None) -> None:
    for _ in range(SIGN_IN_LIMIT.max_attempts):
        assert (await sign_in(known, WRONG)).status_code == 401
    assert (await sign_in(known, WRONG)).status_code == 429


async def number_of(session: AsyncSession, table: Any) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


async def test_strangers_do_not_block_a_browser_that_has_signed_in_before(
    client: AsyncClient, session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    await sign_in()
    # The cookie stays after signing out.
    await client.delete("/api/session")
    known = client.cookies[COOKIE]
    assert SESSION_COOKIE not in client.cookies
    await block(sign_in)

    response = await sign_in(known, email=EMAIL.lower())

    assert response.status_code == 200
    # The strangers do not get new attempts by it.
    assert (await sign_in()).status_code == 429


async def test_known_browser_has_a_limit_that_copies_of_the_cookie_share(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    known = (await sign_in()).cookies[COOKIE]

    await block(sign_in, known)

    blocked = await sign_in(known)
    assert (blocked.status_code, blocked.json()["code"]) == (429, "too_many_attempts")
    assert blocked.headers["retry-after"] == str(15 * 60)
    assert await session.scalar(select(KnownBrowser.attempts)) == SIGN_IN_LIMIT.max_attempts
    # Its attempts are not those of the address.
    assert await number_of(session, SignInAttempts) == 0
    assert (await sign_in()).status_code == 200


async def test_block_of_a_known_browser_ends_with_its_time(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    known = (await sign_in()).cookies[COOKIE]
    await block(sign_in, known)
    await session.execute(update(KnownBrowser).values(attempts_reset_at=func.now()))

    assert (await sign_in(known, WRONG)).status_code == 401
    assert await session.scalar(select(KnownBrowser.attempts)) == 1


async def test_signing_in_replaces_the_token_and_starts_the_count_anew(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    first = (await sign_in()).cookies[COOKIE]
    await sign_in(first, WRONG)

    second = (await sign_in(first)).cookies[COOKIE]

    assert second != first
    assert (await session.scalars(select(KnownBrowser.attempts))).all() == [0]
    # A copy of the old cookie is a stranger.
    await block(sign_in)
    assert (await sign_in(first)).status_code == 429
    assert (await sign_in(second)).status_code == 200


async def test_cookie_of_another_account_or_an_invented_one_counts_as_none(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    other = await make_account_with_password(session)
    of_other = (await sign_in(email=other.email)).cookies[COOKIE]
    await block(sign_in)

    for known in (of_other, "invented-token", "", "...", ".".join(["x"] * 1000)):
        blocked = await sign_in(known)
        assert (blocked.status_code, blocked.json()["code"]) == (429, "too_many_attempts")


async def test_answers_with_a_cookie_do_not_tell_whether_the_address_exists(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    own = await make_account_with_password(session)
    known = (await sign_in(email=own.email)).cookies[COOKIE]

    for _ in range(SIGN_IN_LIMIT.max_attempts + 1):
        of_account = await sign_in(known, WRONG)
        of_nobody = await sign_in(known, WRONG, email="nobody@example.com")

        assert of_account.status_code == of_nobody.status_code
        assert of_account.json() == of_nobody.json()
        assert "set-cookie" not in of_account.headers
        assert "set-cookie" not in of_nobody.headers
    assert of_account.status_code == 429


async def test_shared_computer_is_known_for_everyone_who_signed_in_there(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)
    other = await make_account_with_password(session)
    known = (await sign_in()).cookies[COOKIE]
    known = (await sign_in(known, email=other.email)).cookies[COOKIE]
    await block(sign_in)

    assert (await sign_in(known)).status_code == 200


async def test_cookie_keeps_only_the_latest_accounts(
    session: AsyncSession, sign_in: SignIn
) -> None:
    known = None
    for _ in range(MAX_ACCOUNTS_PER_BROWSER + 1):
        account = await make_account_with_password(session)
        known = (await sign_in(known, email=account.email)).cookies[COOKIE]

    assert known is not None
    assert len(known.split(".")) == MAX_ACCOUNTS_PER_BROWSER
    # A copy of the cookie does not keep the dropped one.
    assert await number_of(session, KnownBrowser) == MAX_ACCOUNTS_PER_BROWSER


async def test_expired_browser_is_a_stranger_and_is_later_deleted(
    session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session, email=EMAIL)
    known = "invented-token"
    expired = KnownBrowser(
        account_id=account.id,
        token_hash=hash_token(known),
        created_at=func.now() - KNOWN_BROWSER_LIFETIME,
        expires_at=func.now(),
    )
    session.add(expired)
    await session.flush()
    await block(sign_in)
    assert (await sign_in(known)).status_code == 429

    other = await make_account_with_password(session)
    renewed = (await sign_in(known, email=other.email)).cookies[COOKIE]

    assert await number_of(session, KnownBrowser) == 1
    assert "." not in renewed


async def test_cookie_is_protected_and_the_database_does_not_hold_its_value(
    session: AsyncSession, sign_in: SignIn
) -> None:
    await make_account_with_password(session, email=EMAIL)

    response = await sign_in()

    (cookie,) = (c for c in response.headers.get_list("set-cookie") if c.startswith(COOKIE))
    name_and_token, *attributes = cookie.split("; ")
    assert name_and_token.startswith("__Host-")
    max_age = f"Max-Age={int(timedelta(days=365).total_seconds())}"
    assert {"HttpOnly", "Secure", "SameSite=lax", "Path=/", max_age} <= set(attributes)
    assert not [a for a in attributes if a.startswith("Domain")]
    token = response.cookies[COOKIE]
    assert token not in response.text
    stored = (await session.scalars(select(KnownBrowser.token_hash))).one()
    assert token.encode() not in stored
    assert await number_of(session, Event) == 0
