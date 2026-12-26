import json
import re
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.sign_up.service import SIGN_UP_LIFETIME
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT
from sample_hub_api.shared.auth.codes import CODE_LIFETIME, MAX_CODE_ATTEMPTS
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountSession,
    EmailAttempts,
    KnownBrowser,
    SignUp,
)
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.http.sign_in import SessionCookie
from tests.conftest import Outbox
from tests.factories import (
    another_code,
    make_account,
    make_account_with_password,
    make_external_account,
    make_personal_workspace,
)

COOKIE = SessionCookie(is_secure=True).name
EMAIL = "Invented.Person@example.com"
PASSWORD = "Invented-Password-1"

StartSignUp = Callable[..., Awaitable[Response]]


@pytest.fixture
def start(client: AsyncClient) -> StartSignUp:
    async def send(email: str = EMAIL, **values: str) -> Response:
        body = {"name": "Invented Person", "email": email, "password": PASSWORD, **values}
        return await client.post("/api/sign-ups", json=body)

    return send


async def enter(client: AsyncClient, sign_up: Response, code: str) -> Response:
    return await client.post(
        f"/api/sign-ups/{sign_up.json()['id']}/confirmation", json={"code": code}
    )


async def number_of(session: AsyncSession, table: Any) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


async def test_code_from_the_email_creates_the_account_and_signs_in(
    client: AsyncClient, outbox: Outbox, start: StartSignUp
) -> None:
    started = await start(f" {EMAIL} ", name=" Invented Person ")
    assert started.status_code == 202
    assert started.json().keys() == {"id"}
    assert outbox.emails[0].to == EMAIL

    confirmed = await enter(client, started, outbox.last_code())

    assert confirmed.status_code == 201
    assert (confirmed.json()["name"], confirmed.json()["email"]) == ("Invented Person", EMAIL)
    assert (await client.get("/api/session")).json() == confirmed.json()
    client.cookies.clear()
    signed_in = await client.post("/api/session", json={"email": EMAIL, "password": PASSWORD})
    assert signed_in.status_code == 200


async def test_browser_that_signed_up_is_known(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    await enter(client, await start(), outbox.last_code())

    # Counted for the browser and not for the address.
    await client.post("/api/session", json={"email": EMAIL, "password": "another-password"})

    assert await session.scalar(select(KnownBrowser.attempts)) == 1


async def test_nobody_signs_in_before_the_code_is_entered(
    client: AsyncClient, session: AsyncSession, start: StartSignUp
) -> None:
    started = await start()

    signed_in = await client.post("/api/session", json={"email": EMAIL, "password": PASSWORD})

    assert signed_in.json()["code"] == "wrong_credentials"
    assert "set-cookie" not in started.headers
    assert await number_of(session, Account) == 0


async def test_created_account_is_one_event_without_secrets(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    started = await start()
    assert await number_of(session, Event) == 0
    account_id = (await enter(client, started, outbox.last_code())).json()["id"]

    event = (await session.scalars(select(Event))).one()

    account, password, workspace, *templates = event.changes
    assert (str(event.actor_id), event.action) == (account_id, "account.created")
    assert account == {
        "kind": "account",
        "id": account_id,
        "old": None,
        "new": {"name": "Invented Person", "email": EMAIL},
    }
    assert (password["kind"], password["old"], password["new"]) == ("account_password", {}, {})
    assert (workspace["kind"], workspace["old"]) == ("workspace", None)
    assert workspace["new"] == {"personal_account_id": account_id}
    assert [(template["kind"], template["new"]["name"]) for template in templates] == [
        ("step_template", "Crystals"),
        ("step_template", "Sintered samples"),
    ]


async def test_new_account_has_one_personal_workspace(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    await make_personal_workspace(session, await make_account(session))
    await enter(client, await start(), outbox.last_code())

    (workspace,) = (await client.get("/api/workspaces")).json()

    assert workspace["is_personal"] is True
    opened = await client.get(f"/api/workspaces/{workspace['id']}")
    assert (opened.status_code, opened.json()) == (200, workspace)


async def test_database_holds_neither_the_code_nor_the_password(
    session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    await start()

    row = (await session.scalars(select(SignUp))).one()

    assert row.code_hash.startswith("$argon2id$")
    assert row.password_hash.startswith("$argon2id$")
    assert outbox.last_code() != row.code_hash


async def test_known_address_gets_the_same_answers_and_another_email(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    await make_account_with_password(session, email=EMAIL.lower())

    known, unknown = await start(), await start("nobody@example.com")
    code = outbox.last_code()
    known_guess = await enter(client, known, another_code(code))
    unknown_guess = await enter(client, unknown, another_code(code))
    known_id = known.json()["id"]
    known_renewed = await client.post(f"/api/sign-ups/{known_id}/code")

    assert known.status_code == unknown.status_code == 202
    assert known.json().keys() == unknown.json().keys()
    assert known_guess.status_code == unknown_guess.status_code == 400
    assert known_guess.json() == unknown_guess.json()
    assert known_renewed.status_code == 204
    for email in (outbox.emails[0], outbox.emails[2]):
        assert "already has an account" in email.as_text()
        assert not re.search(r"\d{6}", email.subject + email.as_text())


async def test_email_to_a_known_address_says_how_its_account_signs_in(
    session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    account = await make_account_with_password(session, email=EMAIL)
    await start()
    await make_external_account(session, account)
    await make_external_account(session, account)
    await start()

    first, second = (email.as_text() for email in outbox.emails)
    assert "sign in with your password instead" in first
    assert "sign in with your password or Google instead" in second


async def test_guessed_code_does_not_open_an_existing_account(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartSignUp,
) -> None:
    started = await start()
    code = outbox.last_code()
    # The account appears after the code was sent: the only way for a test to know the right code.
    await make_account(session, email=EMAIL.lower(), name="Another Invented Person")

    answers = [await enter(client, started, code) for _ in range(MAX_CODE_ATTEMPTS + 1)]

    assert [a.json()["code"] for a in answers] == ["wrong_code"] * 5 + ["code_expired"]
    assert not any("set-cookie" in a.headers for a in answers)
    assert await session.scalar(select(Account.name)) == "Another Invented Person"
    assert await number_of(session, Event) == 0


async def test_each_sign_up_has_its_own_password_and_code(
    client: AsyncClient, outbox: Outbox, start: StartSignUp
) -> None:
    """Someone else signs up with the same address, before and after its owner."""
    first = await start(password="Another-Password-1")
    first_code = outbox.last_code()
    own = await start()
    own_code = outbox.last_code()
    await start(password="Another-Password-2")

    if first_code != own_code:
        assert (await enter(client, first, own_code)).json()["code"] == "wrong_code"
    assert (await enter(client, own, own_code)).status_code == 201

    client.cookies.clear()
    signed_in = await client.post("/api/session", json={"email": EMAIL, "password": PASSWORD})
    assert signed_in.status_code == 200


async def test_code_works_once(client: AsyncClient, outbox: Outbox, start: StartSignUp) -> None:
    started = await start()
    code = outbox.last_code()
    await enter(client, started, code)

    again = await enter(client, started, code)

    assert (again.status_code, again.json()["code"]) == (410, "code_expired")


async def test_code_stops_working_after_too_many_wrong_ones(
    client: AsyncClient, outbox: Outbox, start: StartSignUp
) -> None:
    started = await start()
    code = outbox.last_code()
    for _ in range(MAX_CODE_ATTEMPTS):
        assert (await enter(client, started, another_code(code))).json()["code"] == "wrong_code"

    refused = await enter(client, started, code)

    assert (refused.status_code, refused.json()["code"]) == (410, "code_expired")


async def test_new_code_replaces_an_expired_one(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    started = await start()
    old_code = outbox.last_code()
    lifetime = await session.scalar(select(SignUp.code_expires_at - SignUp.created_at))
    assert lifetime == CODE_LIFETIME
    await session.execute(
        update(SignUp).values(code_expires_at=func.now(), code_attempts=MAX_CODE_ATTEMPTS)
    )
    assert (await enter(client, started, old_code)).json()["code"] == "code_expired"

    renewed = await client.post(f"/api/sign-ups/{started.json()['id']}/code")

    assert renewed.status_code == 204
    new_code = outbox.last_code()
    if new_code != old_code:
        assert (await enter(client, started, old_code)).json()["code"] == "wrong_code"
    assert (await enter(client, started, new_code)).status_code == 201


async def test_old_sign_up_is_gone_and_later_deleted(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    started = await start()
    await session.execute(
        update(SignUp).values(created_at=func.now() - SIGN_UP_LIFETIME, code_expires_at=func.now())
    )

    for sign_up_id in (started.json()["id"], uuid4()):
        refused = await client.post(f"/api/sign-ups/{sign_up_id}/code")
        assert (refused.status_code, refused.json()["code"]) == (404, "not_found")
    assert len(outbox.emails) == 1

    await start("nobody@example.com")
    assert (await session.scalars(select(SignUp.email))).all() == ["nobody@example.com"]


@pytest.mark.parametrize("has_account", [True, False])
async def test_mailbox_cannot_be_flooded(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartSignUp,
    has_account: bool,
) -> None:
    if has_account:
        await make_account(session, email=EMAIL)
    started = await start()
    path = f"/api/sign-ups/{started.json()['id']}/code"
    assert (await client.post(path)).status_code == 204
    # Other spellings of the same mailbox.
    for email in ("inventedperson@example.com", "Invented.Person+1@example.com", EMAIL.upper()):
        assert (await start(email)).status_code == 202

    refused = [await start(), await client.post(path)]

    for answer in refused:
        assert (answer.status_code, answer.json()["code"]) == (429, "too_many_attempts")
        assert answer.headers["retry-after"] == str(60 * 60)
    assert len(outbox.emails) == EMAIL_LIMIT.max_attempts
    assert (await start("nobody@example.com")).status_code == 202
    await session.execute(update(EmailAttempts).values(resets_at=func.now()))
    assert (await start()).status_code == 202
    assert EMAIL_LIMIT.window == timedelta(hours=1)


async def test_signing_up_replaces_the_session_of_the_browser(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartSignUp
) -> None:
    await enter(client, await start(), outbox.last_code())
    await enter(client, await start("nobody@example.com"), outbox.last_code())

    assert (await client.get("/api/session")).json()["email"] == "nobody@example.com"
    assert await number_of(session, AccountSession) == 1


@pytest.mark.parametrize(
    "values",
    [
        {"name": " "},
        {"name": "x" * 201},
        {"name": "Invented\nPerson"},
        {"name": "Invented\u2028Person"},
        {"name": "Invented\ud800"},
        {"email": "no address"},
        {"email": "person@localhost"},
        {"email": "(1)person@example.com"},
        {"email": "<person@example.com>"},
        {"email": "a,person@example.com"},
        {"email": "=?utf-8?q?person?=@example.com"},
        {"email": "a..b@example.com"},
        {"email": "person@example.com,"},
        {"email": "pеrson@example.com"},  # a Cyrillic "е"
        {"email": f"{'x' * 243}@example.com"},
        {"password": "Invented-1\ud800"},
        {"password": "Invented-1" + "x" * 1015},
        {"role": "owner"},
    ],
)
async def test_malformed_sign_up_is_refused(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, values: dict[str, str]
) -> None:
    body = {"name": "Invented Person", "email": EMAIL, "password": PASSWORD, **values}

    # json.dumps, because `json=` cannot send a lone surrogate.
    response = await client.post(
        "/api/sign-ups", content=json.dumps(body), headers={"Content-Type": "application/json"}
    )

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert PASSWORD not in response.text
    assert not outbox.emails
    assert await number_of(session, SignUp) == 0


@pytest.mark.parametrize(
    "password",
    [
        "Fourteen-Chars",
        "e\u0301" * 8,  # Counts as 8 characters: letter and accent are one.
        "Person1@Example.com",
        "aaaaaaaaaaaaaaa",
        "PasswordPassword",
        "123456789012345",
        "zyxwvutsrqponml",
        "qwertyuiopasdfgh",
    ],
)
async def test_weak_password_is_named_as_the_problem(start: StartSignUp, password: str) -> None:
    response = await start("person1@example.com", password=password)

    (detail,) = response.json()["details"]
    assert (detail["location"], detail["code"]) == (["body", "password"], "weak_password")
    assert password not in response.text


async def test_known_password_is_named_as_the_problem(start: StartSignUp) -> None:
    response = await start(password="Password1234567")

    assert response.status_code == 422
    (detail,) = response.json()["details"]
    assert (detail["location"], detail["code"]) == (["body", "password"], "known_password")
    assert "Password1234567" not in response.text


@pytest.mark.parametrize("password", ["fifteen letters", "пример пароля и"])
async def test_password_needs_no_kinds_of_characters(start: StartSignUp, password: str) -> None:
    assert (await start(password=password)).status_code == 202


@pytest.mark.parametrize("code", ["", "12345", "1234567", "12345a", "١٢٣٤٥٦"])
async def test_malformed_code_is_refused_and_does_not_count(
    client: AsyncClient, session: AsyncSession, start: StartSignUp, code: str
) -> None:
    started = await start()

    assert (await enter(client, started, code)).status_code == 422
    assert await session.scalar(select(SignUp.code_attempts)) == 0
