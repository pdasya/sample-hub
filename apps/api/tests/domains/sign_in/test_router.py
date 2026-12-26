import json
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT
from sample_hub_api.shared.db.accounts import Account, AccountSession, SignInAttempts
from sample_hub_api.shared.http.sign_in import SessionCookie
from tests.factories import PASSWORD, make_account, make_account_with_password

COOKIE = SessionCookie(is_secure=True).name

SignIn = Callable[..., Awaitable[Response]]


@pytest.fixture
def sign_in(client: AsyncClient) -> SignIn:
    async def send(email: str, password: str = PASSWORD) -> Response:
        return await client.post("/api/session", json={"email": email, "password": password})

    return send


async def number_of(session: AsyncSession, table: Any) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


async def test_signed_in_person_is_known(
    client: AsyncClient, session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session, email="Invented.Person@example.com")
    expected = {"id": str(account.id), "name": account.name, "email": account.email}

    signed_in = await sign_in(" invented.person@EXAMPLE.com ")
    current = await client.get("/api/session")

    assert (signed_in.status_code, signed_in.json()) == (200, expected)
    assert (current.status_code, current.json()) == (200, expected)


async def test_scripts_and_other_sites_do_not_get_the_cookie(
    session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)

    response = await sign_in(account.email)

    name_and_token, *attributes = response.headers["set-cookie"].split("; ")
    assert name_and_token.startswith("__Host-")
    assert {"HttpOnly", "Secure", "SameSite=lax", "Path=/"} <= set(attributes)
    assert not [a for a in attributes if a.startswith("Domain")]
    assert response.cookies[COOKIE] not in response.text


async def test_database_does_not_hold_the_token(session: AsyncSession, sign_in: SignIn) -> None:
    account = await make_account_with_password(session)

    token = (await sign_in(account.email)).cookies[COOKIE]

    stored = (await session.scalars(select(AccountSession.token_hash))).one()
    assert token.encode() not in stored


async def test_answer_does_not_tell_whether_the_address_exists(
    session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)
    without_password = await make_account(session)

    answers = [
        await sign_in(account.email, "another-password"),
        await sign_in(without_password.email),
        await sign_in("nobody@example.com"),
    ]

    assert {answer.status_code for answer in answers} == {401}
    assert answers[0].json()["code"] == "wrong_credentials"
    assert answers[0].json() == answers[1].json() == answers[2].json()
    assert not any("set-cookie" in answer.headers for answer in answers)


async def test_session_does_not_work_after_signing_out(
    client: AsyncClient, session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)
    token = (await sign_in(account.email)).cookies[COOKIE]

    signed_out = await client.delete("/api/session")

    assert signed_out.status_code == 204
    assert COOKIE not in client.cookies
    # Someone may have kept a copy of the cookie.
    client.cookies.set(COOKIE, token)
    refused = await client.get("/api/session")
    assert (refused.status_code, refused.json()["code"]) == (401, "not_signed_in")


async def test_signing_out_leaves_other_browsers_signed_in(
    client: AsyncClient, session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)
    other_token = (await sign_in(account.email)).cookies[COOKIE]
    client.cookies.clear()
    await sign_in(account.email)

    await client.delete("/api/session")

    client.cookies.set(COOKIE, other_token)
    assert (await client.get("/api/session")).status_code == 200


async def test_signing_out_without_a_session_is_no_error(client: AsyncClient) -> None:
    assert (await client.delete("/api/session")).status_code == 204


@pytest.mark.parametrize("token", [None, "", "invented-token"])
async def test_unknown_session_is_refused(client: AsyncClient, token: str | None) -> None:
    if token is not None:
        client.cookies.set(COOKIE, token)

    response = await client.get("/api/session")

    assert (response.status_code, response.json()["code"]) == (401, "not_signed_in")


async def test_expired_session_is_refused_and_later_deleted(
    client: AsyncClient, session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)
    await sign_in(account.email)
    await session.execute(
        update(AccountSession).values(
            created_at=func.now() - timedelta(days=30), expires_at=func.now()
        )
    )

    assert (await client.get("/api/session")).status_code == 401

    client.cookies.clear()
    await sign_in(account.email)
    assert await number_of(session, AccountSession) == 1


async def test_signing_in_again_replaces_the_session(
    session: AsyncSession, sign_in: SignIn
) -> None:
    account = await make_account_with_password(session)

    first = (await sign_in(account.email)).cookies[COOKIE]
    second = (await sign_in(account.email)).cookies[COOKIE]

    assert first != second
    assert await number_of(session, AccountSession) == 1


@pytest.mark.parametrize("has_account", [True, False])
async def test_too_many_failures_block_the_address(
    session: AsyncSession, sign_in: SignIn, has_account: bool
) -> None:
    email = "Invented.Person@example.com"
    if has_account:
        await make_account_with_password(session, email=email)
    other = await make_account_with_password(session)
    for _ in range(SIGN_IN_LIMIT.max_attempts):
        assert (await sign_in(email, "another-password")).status_code == 401

    blocked = await sign_in(email.lower())

    assert (blocked.status_code, blocked.json()["code"]) == (429, "too_many_attempts")
    assert blocked.headers["retry-after"] == str(15 * 60)
    assert (await sign_in(other.email)).status_code == 200


async def test_block_ends_with_its_time(session: AsyncSession, sign_in: SignIn) -> None:
    account = await make_account_with_password(session)
    for _ in range(SIGN_IN_LIMIT.max_attempts + 1):
        await sign_in(account.email, "another-password")
    await session.execute(update(SignInAttempts).values(resets_at=func.now()))

    assert (await sign_in(account.email, "another-password")).status_code == 401
    assert (await session.scalars(select(SignInAttempts.attempts))).all() == [1]


async def test_success_starts_the_count_anew(session: AsyncSession, sign_in: SignIn) -> None:
    account = await make_account_with_password(session)
    for _ in range(SIGN_IN_LIMIT.max_attempts - 1):
        await sign_in(account.email, "another-password")

    assert (await sign_in(account.email)).status_code == 200

    assert await number_of(session, SignInAttempts) == 0


@pytest.mark.parametrize(
    "body",
    [
        {"email": "person@example.com"},
        {"email": "person@example.com", "password": ""},
        {"email": "person@example.com", "password": "x" * 1025},
        {"email": "person@example.com", "password": "\ud800"},
        {"email": "no address", "password": "invented-secret"},
        {"email": "person@example.com", "password": "invented-secret", "role": "owner"},
    ],
)
async def test_malformed_request_is_refused(client: AsyncClient, body: dict[str, str]) -> None:
    # json.dumps, because `json=` cannot send a lone surrogate.
    response = await client.post(
        "/api/session", content=json.dumps(body), headers={"Content-Type": "application/json"}
    )

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert "invented-secret" not in response.text


@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded"])
async def test_form_of_another_site_cannot_sign_in(
    client: AsyncClient, session: AsyncSession, content_type: str
) -> None:
    """Browsers send these types to other sites without asking the server first."""
    account: Account = await make_account_with_password(session)

    response = await client.post(
        "/api/session",
        content=f'{{"email": "{account.email}", "password": "{PASSWORD}"}}',
        headers={"Content-Type": content_type},
    )

    assert response.status_code == 422
