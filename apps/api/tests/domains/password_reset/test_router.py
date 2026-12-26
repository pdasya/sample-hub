import re
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.password_reset.service import CODES_LIMIT
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT, SIGN_IN_LIMIT, count_attempt
from sample_hub_api.shared.auth.codes import CODE_LIFETIME, MAX_CODE_ATTEMPTS
from sample_hub_api.shared.db.accounts import (
    AccountSession,
    EmailAttempts,
    ExternalAccount,
    KnownBrowser,
    PasswordReset,
    PasswordResetAttempts,
)
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.http.sign_in import KnownBrowserCookie, SessionCookie
from tests.conftest import Outbox, RunJobs
from tests.factories import (
    PASSWORD,
    another_code,
    make_account,
    make_account_with_password,
    make_external_account,
)

COOKIE = SessionCookie(is_secure=True).name
KNOWN_COOKIE = KnownBrowserCookie(is_secure=True).name
EMAIL = "Invented.Person@example.com"
NEW_PASSWORD = "another invented phrase"

StartReset = Callable[..., Awaitable[Response]]


@pytest.fixture
def start(client: AsyncClient) -> StartReset:
    async def send(email: str = EMAIL) -> Response:
        return await client.post("/api/password-resets", json={"email": email})

    return send


async def finish(
    client: AsyncClient, started: Response, code: str, password: str = NEW_PASSWORD
) -> Response:
    return await client.post(
        f"/api/password-resets/{started.json()['id']}/password",
        json={"code": code, "password": password},
    )


async def sign_in(client: AsyncClient, password: str, email: str = EMAIL) -> Response:
    return await client.post("/api/session", json={"email": email, "password": password})


async def number_of(session: AsyncSession, table: Any) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


async def test_code_from_the_email_changes_the_password_and_signs_in(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    account = await make_account_with_password(session, email=EMAIL)

    started = await start(f" {EMAIL.upper()} ")
    finished = await finish(client, started, outbox.last_code())

    assert started.status_code == 202
    assert started.json().keys() == {"id"}
    assert outbox.emails[0].to == EMAIL
    assert (finished.status_code, finished.json()["id"]) == (200, str(account.id))
    assert (await client.get("/api/session")).json() == finished.json()
    client.cookies.clear()
    assert (await sign_in(client, PASSWORD)).json()["code"] == "wrong_credentials"
    assert (await sign_in(client, NEW_PASSWORD)).status_code == 200


async def test_old_sessions_stop_working_and_those_of_others_stay(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    other = await make_account_with_password(session)
    old_token = (await sign_in(client, PASSWORD)).cookies[COOKIE]
    client.cookies.clear()
    other_token = (await sign_in(client, PASSWORD, other.email)).cookies[COOKIE]
    client.cookies.clear()

    await finish(client, await start(), outbox.last_code())

    for token, status in ((old_token, 401), (other_token, 200)):
        client.cookies.clear()
        client.cookies.set(COOKIE, token)
        assert (await client.get("/api/session")).status_code == status


async def test_only_the_browser_of_the_new_password_stays_known(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    old = (await sign_in(client, PASSWORD)).cookies[KNOWN_COOKIE]
    client.cookies.clear()
    of_other = await make_account_with_password(session)
    await sign_in(client, PASSWORD, of_other.email)
    client.cookies.clear()

    finished = await finish(client, await start(), outbox.last_code())
    new = finished.cookies[KNOWN_COOKIE]

    client.cookies.clear()
    for _ in range(SIGN_IN_LIMIT.max_attempts):
        await sign_in(client, "another-password")
    for known, status in ((old, 429), (new, 200)):
        client.cookies.clear()
        client.cookies.set(KNOWN_COOKIE, known)
        assert (await sign_in(client, NEW_PASSWORD)).status_code == status
    # One is of the other account.
    assert await number_of(session, KnownBrowser) == 2


async def test_session_of_another_account_in_this_browser_is_replaced(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    other = await make_account_with_password(session)
    await sign_in(client, PASSWORD, other.email)

    await finish(client, await start(), outbox.last_code())

    assert (await client.get("/api/session")).json()["email"] == EMAIL
    assert await number_of(session, AccountSession) == 1


async def test_changed_password_is_one_event_without_secrets_and_the_owner_is_told(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartReset,
    run_jobs: RunJobs,
) -> None:
    account = await make_account_with_password(session, email=EMAIL)
    started = await start()
    assert await number_of(session, Event) == 0

    await finish(client, started, outbox.last_code())
    await run_jobs()

    event = (await session.scalars(select(Event))).one()
    (change,) = event.changes
    assert (event.actor_id, event.action) == (account.id, "account_password.changed")
    assert (change["kind"], change["old"], change["new"]) == ("account_password", {}, {})
    assert (outbox.emails[-1].to, len(outbox.emails)) == (EMAIL, 2)
    assert "was changed" in outbox.emails[-1].subject


async def test_answers_do_not_tell_whether_the_address_has_an_account(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    without_password = await make_account(session)
    await make_external_account(session, without_password)

    known = await start()
    code = outbox.last_code()
    others = [await start("nobody@example.com"), await start(without_password.email)]

    assert [email.to for email in outbox.emails] == [EMAIL, without_password.email]
    known_guess = await finish(client, known, another_code(code))
    for other in others:
        assert (other.status_code, other.json().keys()) == (202, known.json().keys())
        guess = await finish(client, other, "000000")
        assert (guess.status_code, guess.json()) == (400, known_guess.json())


async def test_right_guess_for_an_address_without_an_account_is_a_wrong_code(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartReset,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sample_hub_api.domains.password_reset.service.new_code", lambda: "482913")
    started = await start("nobody@example.com")

    answers = [await finish(client, started, "482913") for _ in range(MAX_CODE_ATTEMPTS + 1)]

    assert [a.json()["code"] for a in answers] == ["wrong_code"] * 5 + ["code_expired"]
    assert not outbox.emails
    assert await number_of(session, Event) == 0


async def test_code_works_once_and_ends_the_other_ones(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    first = await start(EMAIL.lower())
    first_code = outbox.last_code()
    second = await start()
    second_code = outbox.last_code()
    assert (await finish(client, second, second_code)).status_code == 200

    for started, code in ((second, second_code), (first, first_code)):
        again = await finish(client, started, code)
        assert (again.status_code, again.json()["code"]) == (410, "code_expired")


async def test_expired_code_is_refused_and_later_deleted(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    started = await start()
    assert await session.scalar(select(PasswordReset.code_expires_at - func.now())) == CODE_LIFETIME
    await session.execute(update(PasswordReset).values(code_expires_at=func.now()))

    refused = await finish(client, started, outbox.last_code())

    assert (refused.status_code, refused.json()["code"]) == (410, "code_expired")
    await start("nobody@example.com")
    assert (await session.scalars(select(PasswordReset.email))).all() == ["nobody@example.com"]


async def test_unknown_reset_is_refused_like_an_expired_one(client: AsyncClient) -> None:
    refused = await client.post(
        f"/api/password-resets/{uuid4()}/password",
        json={"code": "482913", "password": NEW_PASSWORD},
    )

    assert (refused.status_code, refused.json()["code"]) == (410, "code_expired")


async def test_code_stops_working_after_too_many_wrong_ones(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    started = await start()
    code = outbox.last_code()
    for _ in range(MAX_CODE_ATTEMPTS):
        guess = await finish(client, started, another_code(code))
        assert guess.json()["code"] == "wrong_code"

    assert (await finish(client, started, code)).json()["code"] == "code_expired"


@pytest.mark.parametrize("has_account", [True, False])
async def test_new_codes_do_not_give_endless_guesses(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartReset,
    monkeypatch: pytest.MonkeyPatch,
    has_account: bool,
) -> None:
    monkeypatch.setattr("sample_hub_api.domains.password_reset.service.new_code", lambda: "482913")
    if has_account:
        await make_account_with_password(session, email=EMAIL)
    unused = await start()
    guesses: list[str] = []
    for email in (EMAIL, EMAIL.upper()):
        started = await start(email)
        guesses += [
            (await finish(client, started, "000000")).json()["code"]
            for _ in range(MAX_CODE_ATTEMPTS)
        ]

    sent = len(outbox.emails)

    counted = await session.scalar(select(EmailAttempts.attempts))

    blocked = [
        await finish(client, started, "482913"),
        await finish(client, unused, "482913"),
        await start(),
        await start(EMAIL.upper()),
    ]

    assert guesses == ["wrong_code"] * 9 + ["too_many_codes"]
    for answer in blocked:
        assert (answer.status_code, answer.json()["code"]) == (429, "too_many_codes")
        assert answer.headers["retry-after"] == str(24 * 60 * 60)
    assert len(outbox.emails) == sent
    assert await session.scalar(select(EmailAttempts.attempts)) == counted
    assert (CODES_LIMIT.max_attempts, CODES_LIMIT.window) == (10, timedelta(days=1))


async def test_codes_are_sent_again_after_the_block(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    for _ in range(CODES_LIMIT.max_attempts):
        await count_attempt(session, CODES_LIMIT, EMAIL)
    assert (await start()).status_code == 429
    await session.execute(update(PasswordResetAttempts).values(resets_at=func.now()))

    finished = await finish(client, await start(), outbox.last_code())

    assert finished.status_code == 200


async def test_changed_password_starts_the_counts_anew(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    for _ in range(SIGN_IN_LIMIT.max_attempts + 1):
        blocked = await sign_in(client, "a wrong password")
    assert blocked.status_code == 429

    await finish(client, await start(), outbox.last_code())

    assert await number_of(session, PasswordResetAttempts) == 0
    client.cookies.clear()
    assert (await sign_in(client, NEW_PASSWORD)).status_code == 200


async def test_emails_share_the_limit_with_signing_up(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    await make_account_with_password(session, email=EMAIL)
    sign_up = {"name": "Invented Person", "email": EMAIL, "password": NEW_PASSWORD}
    await client.post("/api/sign-ups", json=sign_up)
    for _ in range(EMAIL_LIMIT.max_attempts - 1):
        assert (await start()).status_code == 202

    refused = await start()

    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_attempts")
    assert len(outbox.emails) == EMAIL_LIMIT.max_attempts


@pytest.mark.parametrize(
    ("password", "problem"),
    [
        ("fourteen chars", "weak_password"),
        ("passwordpassword", "weak_password"),
        (EMAIL.lower(), "weak_password"),
        ("correct horse battery staple", "known_password"),
    ],
)
async def test_weak_password_is_named_and_does_not_count_as_an_attempt(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    start: StartReset,
    password: str,
    problem: str,
) -> None:
    await make_account_with_password(session, email=EMAIL)
    started = await start()
    code = outbox.last_code()

    refused = await finish(client, started, code, password)

    assert (refused.status_code, refused.json()["code"]) == (422, "validation_error")
    (detail,) = refused.json()["details"]
    assert (detail["location"], detail["code"]) == (["body", "password"], problem)
    assert password not in refused.text
    assert await session.scalar(select(PasswordReset.code_attempts)) == 0
    assert (await finish(client, started, code)).status_code == 200


@pytest.mark.parametrize(
    "values",
    [{"code": "12345"}, {"code": "12345a"}, {"password": ""}, {"email": EMAIL}],
)
async def test_malformed_new_password_is_refused(
    client: AsyncClient, session: AsyncSession, start: StartReset, values: dict[str, str]
) -> None:
    started = await start()

    refused = await client.post(
        f"/api/password-resets/{started.json()['id']}/password",
        json={"code": "482913", "password": NEW_PASSWORD, **values},
    )

    assert refused.status_code == 422
    assert await session.scalar(select(PasswordReset.code_attempts)) == 0


@pytest.mark.parametrize("body", [{}, {"email": "person"}, {"email": EMAIL, "role": "owner"}])
async def test_malformed_request_sends_nothing(
    client: AsyncClient, session: AsyncSession, body: dict[str, str]
) -> None:
    assert (await client.post("/api/password-resets", json=body)).status_code == 422
    assert await number_of(session, PasswordReset) == 0


async def test_account_without_a_password_is_told_how_it_signs_in(
    client: AsyncClient, session: AsyncSession, outbox: Outbox
) -> None:
    account = await make_account(session, email="Person@example.com")
    await make_external_account(session, account)

    response = await client.post("/api/password-resets", json={"email": "person@example.com"})

    assert response.status_code == 202
    (email,) = outbox.emails
    assert email.to == "Person@example.com"
    assert "signs in with Google" in email.as_text()
    assert not re.search(r"\d{6}", email.subject + email.as_text())


async def test_new_password_disconnects_other_services(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, start: StartReset
) -> None:
    """Whoever had taken over the account can have linked a Google account of their own."""
    account = await make_account_with_password(session, email=EMAIL)
    linked = await make_external_account(session, account)
    other = await make_external_account(session, await make_account(session))

    assert (await finish(client, await start(), outbox.last_code())).status_code == 200

    assert (await session.scalars(select(ExternalAccount.id))).all() == [other.id]
    event = (await session.scalars(select(Event))).one()
    assert event.changes[1] == {
        "kind": "external_account",
        "id": str(linked.id),
        "old": {
            "account_id": str(account.id),
            "provider": "google",
            "subject": linked.subject,
        },
        "new": None,
    }
