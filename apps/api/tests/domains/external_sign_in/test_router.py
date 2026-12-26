"""Signing in with Google. The stand-in answers instead of its token endpoint."""

import base64
import hashlib
import json
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.external_sign_in import providers
from sample_hub_api.domains.external_sign_in.providers import ProviderFailedError, google_client
from sample_hub_api.domains.external_sign_in.router import ExternalSignInCookie, get_providers
from sample_hub_api.domains.external_sign_in.service import EXTERNAL_SIGN_IN_LIFETIME
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT, SIGN_IN_LIMIT
from sample_hub_api.shared.auth.codes import MAX_CODE_ATTEMPTS
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountSession,
    ExternalAccount,
    ExternalSignIn,
    KnownBrowser,
    Provider,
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

PATH = "/api/external-sign-in"
FLOW_COOKIE = ExternalSignInCookie(is_secure=True).name
SESSION_COOKIE = SessionCookie(is_secure=True).name
KNOWN_COOKIE = KnownBrowserCookie(is_secure=True).name
CLIENT_ID = "invented-client"
SUBJECT = "100000000000000000001"
GMAIL = "Invented.Person@gmail.com"
# Google checked this address once, but does not run its mailbox.
FOREIGN = "invented.person@example.com"


class FakeGoogle:
    """Remembers what the browser was sent there with, and answers as Google does."""

    def __init__(self) -> None:
        self.claims: dict[str, Any] = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "sub": SUBJECT,
            "email": GMAIL,
            "email_verified": True,
            "name": "Invented Person",
            "exp": int(time.time()) + 3600,
        }
        self.answer: Any = None
        self.challenges: dict[str, str] = {}
        self.nonce = ""
        self.forms: list[dict[str, str]] = []

    def visit(self, url: str) -> dict[str, str]:
        """The person signs in there. Returns what is added to the address of the web app."""
        query = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        code = f"invented-code-{len(self.challenges)}"
        self.challenges[code] = query["code_challenge"]
        self.nonce = query["nonce"]
        return {"provider": "google", "code": code, "state": query["state"]}

    def exchange(self, _: str, form: dict[str, str]) -> Any:
        self.forms.append(form)
        digest = hashlib.sha256(form["code_verifier"].encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        if self.challenges.pop(form["code"], None) != challenge:
            raise ProviderFailedError("invalid_grant")
        if self.answer is not None:
            return self.answer
        claims = {"nonce": self.nonce, **self.claims}
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
        return {"id_token": f"e30.{payload}.invented"}


@pytest.fixture
def google(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> FakeGoogle:
    fake = FakeGoogle()
    client = google_client(
        CLIENT_ID, SecretStr("invented-secret"), web_url="https://hub.example.com"
    )
    app.dependency_overrides[get_providers] = lambda: {Provider.GOOGLE: client}
    monkeypatch.setattr(providers, "_post_form", fake.exchange)
    return fake


async def start(client: AsyncClient) -> str:
    response = await client.post(PATH, json={"provider": "google"})
    assert response.status_code == 201
    return str(response.json()["authorization_url"])


async def sign_in(client: AsyncClient, google: FakeGoogle) -> Response:
    return await client.post(f"{PATH}/answer", json=google.visit(await start(client)))


async def number_of(session: AsyncSession, table: Any) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


async def assert_nobody_signed_in(client: AsyncClient, session: AsyncSession) -> None:
    assert SESSION_COOKIE not in client.cookies
    assert await number_of(session, AccountSession) == 0
    assert await number_of(session, ExternalAccount) == 0


async def test_new_person_gets_an_account_and_is_signed_in(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, outbox: Outbox
) -> None:
    response = await sign_in(client, google)

    assert response.status_code == 200
    account = response.json()["account"]
    assert response.json() == {"step": "signed_in", "account": account}
    assert (account["name"], account["email"]) == ("Invented Person", GMAIL)
    assert (await client.get("/api/session")).json() == account
    (workspace,) = (await client.get("/api/workspaces")).json()
    assert workspace["is_personal"] is True
    assert FLOW_COOKIE not in client.cookies
    assert await number_of(session, ExternalSignIn) == 0
    assert not outbox.emails

    event = (await session.scalars(select(Event))).one()
    assert (str(event.actor_id), event.action) == (account["id"], "account.created")
    assert [change["kind"] for change in event.changes] == [
        "account",
        "external_account",
        "workspace",
        "step_template",
        "step_template",
    ]
    assert event.changes[1]["new"] == {
        "account_id": account["id"],
        "provider": "google",
        "subject": SUBJECT,
    }


async def test_known_person_is_recognised_by_the_identifier_and_not_by_the_address(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    account = await make_account(session, email="old.address@example.com")
    await make_external_account(session, account, subject=SUBJECT)
    other = await make_account_with_password(session, email=GMAIL)

    response = await sign_in(client, google)

    assert response.json()["account"]["id"] == str(account.id) != str(other.id)
    assert response.json()["account"]["email"] == "old.address@example.com"
    assert await number_of(session, Account) == 2
    assert await number_of(session, Event) == 0


async def test_session_lasts_as_long_as_after_a_password(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    await make_account_with_password(session, email=FOREIGN)
    with_password = await client.post("/api/session", json={"email": FOREIGN, "password": PASSWORD})
    with_google = await sign_in(client, google)

    def attributes(response: Response) -> list[str]:
        (cookie,) = (
            c for c in response.headers.get_list("set-cookie") if c.startswith(SESSION_COOKIE)
        )
        return sorted(cookie.split("; ")[1:])

    assert attributes(with_google) == attributes(with_password)
    # The new session replaced the previous one of this browser.
    assert await number_of(session, AccountSession) == 1


async def test_google_is_asked_with_everything_that_ties_the_answer_to_this_browser(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    url = await start(client)
    token = client.cookies[FLOW_COOKIE]

    query = parse_qs(urlsplit(url).query)
    assert url.startswith("https://accounts.google.com/")
    assert query["redirect_uri"] == ["https://hub.example.com/sign-in/google"]
    assert query["code_challenge_method"] == ["S256"]
    assert token not in url
    stored = (await session.scalars(select(ExternalSignIn))).one()
    assert stored.token_hash == hashlib.sha256(token.encode()).digest()

    await client.post(f"{PATH}/answer", json=google.visit(url))
    assert google.forms[0]["client_secret"] == "invented-secret"
    assert google.forms[0]["redirect_uri"] == query["redirect_uri"][0]


async def test_address_of_an_account_is_linked_only_after_signing_in_to_it(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    account = await make_account_with_password(session, email=GMAIL.lower())

    response = await sign_in(client, google)

    assert response.json() == {"step": "link_account", "email": GMAIL, "has_password": True}
    await assert_nobody_signed_in(client, session)

    wrong = await client.post(f"{PATH}/link", json={"email": GMAIL, "password": "another-password"})
    assert (wrong.status_code, wrong.json()["code"]) == (401, "wrong_credentials")
    await assert_nobody_signed_in(client, session)

    linked = await client.post(f"{PATH}/link", json={"email": GMAIL, "password": PASSWORD})
    assert linked.json()["account"]["id"] == str(account.id)
    assert (await client.get("/api/session")).json()["id"] == str(account.id)
    event = (await session.scalars(select(Event))).one()
    assert (event.actor_id, event.action) == (account.id, "external_account.linked")
    assert event.changes[0]["new"]["subject"] == SUBJECT

    client.cookies.clear()
    again = await sign_in(client, google)
    assert again.json()["account"]["id"] == str(account.id)


async def test_guessing_the_password_while_linking_has_the_limit_of_signing_in(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    await make_account_with_password(session, email=GMAIL)
    await sign_in(client, google)
    for _ in range(SIGN_IN_LIMIT.max_attempts):
        await client.post(f"{PATH}/link", json={"email": GMAIL, "password": "another-password"})

    refused = await client.post(f"{PATH}/link", json={"email": GMAIL, "password": PASSWORD})

    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_attempts")
    await assert_nobody_signed_in(client, session)


async def test_strangers_do_not_keep_a_known_browser_from_linking(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    await make_account_with_password(session, email=GMAIL)
    credentials = {"email": GMAIL, "password": PASSWORD}
    known = (await client.post("/api/session", json=credentials)).cookies[KNOWN_COOKIE]
    client.cookies.clear()
    for _ in range(SIGN_IN_LIMIT.max_attempts):
        await client.post("/api/session", json={**credentials, "password": "another-password"})
    client.cookies.set(KNOWN_COOKIE, known)
    await sign_in(client, google)

    linked = await client.post(f"{PATH}/link", json=credentials)

    assert linked.status_code == 200


async def test_browser_that_signed_in_with_google_is_known(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    account = await make_account_with_password(session, email=GMAIL)
    await make_external_account(session, account, subject=SUBJECT)
    await sign_in(client, google)

    # Counted for the browser and not for the address.
    await client.post("/api/session", json={"email": GMAIL, "password": "another-password"})

    assert await session.scalar(select(KnownBrowser.attempts)) == 1


async def test_account_without_a_password_says_so(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    await make_external_account(session, await make_account(session, email=GMAIL))

    response = await sign_in(client, google)

    assert response.json() == {"step": "link_account", "email": GMAIL, "has_password": False}
    refused = await client.post(f"{PATH}/link", json={"email": GMAIL, "password": PASSWORD})
    assert refused.json()["code"] == "wrong_credentials"


@pytest.mark.parametrize(
    ("claims", "is_confirmed"),
    [
        ({"email": GMAIL}, True),
        ({"email": GMAIL, "email_verified": False}, False),
        ({"email": FOREIGN, "hd": "example.com"}, True),
        ({"email": FOREIGN, "hd": "example.com", "email_verified": False}, False),
        ({"email": FOREIGN}, False),
        ({"email": "person@gmail.com.example.com"}, False),
    ],
)
async def test_only_an_address_that_google_runs_needs_no_code(
    client: AsyncClient,
    session: AsyncSession,
    google: FakeGoogle,
    outbox: Outbox,
    claims: dict[str, Any],
    is_confirmed: bool,
) -> None:
    google.claims.update(claims)

    response = await sign_in(client, google)

    assert response.json()["step"] == ("signed_in" if is_confirmed else "enter_code")
    assert len(outbox.emails) == (0 if is_confirmed else 1)
    assert await number_of(session, Account) == int(is_confirmed)


async def test_code_from_the_email_creates_the_account(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, outbox: Outbox
) -> None:
    google.claims["email"] = FOREIGN
    response = await sign_in(client, google)
    assert response.json() == {"step": "enter_code", "email": FOREIGN}
    code = outbox.last_code()
    wrong = await client.post(f"{PATH}/confirmation", json={"code": another_code(code)})
    assert (wrong.status_code, wrong.json()["code"]) == (400, "wrong_code")
    await assert_nobody_signed_in(client, session)

    confirmed = await client.post(f"{PATH}/confirmation", json={"code": code})

    assert confirmed.json()["account"]["email"] == FOREIGN
    assert (await client.get("/api/session")).status_code == 200
    client.cookies.clear()
    # Only the first time.
    assert (await sign_in(client, google)).json()["step"] == "signed_in"


async def test_code_of_an_address_with_an_account_opens_nothing_but_the_way_to_link(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, outbox: Outbox
) -> None:
    google.claims["email"] = FOREIGN
    await make_account_with_password(session, email=FOREIGN)

    # Nothing here tells that the address has an account.
    assert (await sign_in(client, google)).json() == {"step": "enter_code", "email": FOREIGN}
    assert "account" not in outbox.emails[-1].as_text()
    early = await client.post(f"{PATH}/link", json={"email": FOREIGN, "password": PASSWORD})
    assert (early.status_code, early.json()["code"]) == (410, "external_sign_in_ended")

    confirmed = await client.post(f"{PATH}/confirmation", json={"code": outbox.last_code()})
    assert confirmed.json() == {"step": "link_account", "email": FOREIGN, "has_password": True}
    await assert_nobody_signed_in(client, session)
    for path, body in (("code", None), ("confirmation", {"code": outbox.last_code()})):
        again = await client.post(f"{PATH}/{path}", json=body)
        assert again.json()["code"] == "external_sign_in_ended"
    linked = await client.post(f"{PATH}/link", json={"email": FOREIGN, "password": PASSWORD})
    assert linked.json()["step"] == "signed_in"


async def test_code_has_the_limits_of_signing_up(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, outbox: Outbox
) -> None:
    google.claims["email"] = FOREIGN
    await sign_in(client, google)
    first = outbox.last_code()
    for _ in range(MAX_CODE_ATTEMPTS):
        await client.post(f"{PATH}/confirmation", json={"code": another_code(first)})
    spent = await client.post(f"{PATH}/confirmation", json={"code": first})
    assert (spent.status_code, spent.json()["code"]) == (410, "code_expired")

    for _ in range(EMAIL_LIMIT.max_attempts - 1):
        assert (await client.post(f"{PATH}/code")).status_code == 204
    refused = [await client.post(f"{PATH}/code"), await sign_in(client, google)]

    assert [(r.status_code, r.json()["code"]) for r in refused] == [(429, "too_many_attempts")] * 2
    assert len(outbox.emails) == EMAIL_LIMIT.max_attempts


async def test_answer_works_once(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    answer = google.visit(await start(client))
    token = client.cookies[FLOW_COOKIE]
    assert (await client.post(f"{PATH}/answer", json=answer)).status_code == 200
    client.cookies.clear()
    client.cookies.set(FLOW_COOKIE, token)

    again = await client.post(f"{PATH}/answer", json=answer)

    assert (again.status_code, again.json()["code"]) == (410, "external_sign_in_ended")
    assert SESSION_COOKIE not in client.cookies
    assert len(google.forms) == 1


async def test_repeated_answer_is_refused_while_the_code_is_awaited(
    client: AsyncClient, google: FakeGoogle, outbox: Outbox
) -> None:
    google.claims["email"] = FOREIGN
    answer = google.visit(await start(client))
    await client.post(f"{PATH}/answer", json=answer)

    again = await client.post(f"{PATH}/answer", json=answer)

    assert again.json()["code"] == "external_sign_in_ended"
    assert (len(google.forms), len(outbox.emails)) == (1, 1)


async def test_answer_for_another_browser_is_refused_and_ends_nothing_here(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    """Otherwise a link from a stranger would sign a person in to the account of the stranger."""
    foreign = google.visit(await start(client))
    client.cookies.clear()
    without_cookie = await client.post(f"{PATH}/answer", json=foreign)
    own_url = await start(client)
    in_this_browser = await client.post(f"{PATH}/answer", json=foreign)
    not_ascii = await client.post(f"{PATH}/answer", json={**foreign, "state": "é"})

    for refused in (without_cookie, in_this_browser, not_ascii):
        assert (refused.status_code, refused.json()["code"]) == (410, "external_sign_in_ended")
    assert not google.forms
    await assert_nobody_signed_in(client, session)
    assert (await client.post(f"{PATH}/answer", json=google.visit(own_url))).json()[
        "step"
    ] == "signed_in"


async def test_old_sign_in_is_refused_and_later_deleted(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    answer = google.visit(await start(client))
    await session.execute(
        update(ExternalSignIn).values(created_at=func.now() - EXTERNAL_SIGN_IN_LIFETIME)
    )

    refused = await client.post(f"{PATH}/answer", json=answer)

    assert refused.json()["code"] == "external_sign_in_ended"
    await start(client)
    assert await number_of(session, ExternalSignIn) == 1


@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://accounts.example.com"},
        {"aud": "another-client"},
        {"nonce": "of-another-sign-in"},
        {"exp": int(time.time()) - 3600},
        {"sub": ""},
        {"sub": "1" * 256},
        {"email": None},
        {"email": "pеrson@gmail.com"},  # a Cyrillic "е"
    ],
)
async def test_id_token_that_does_not_fit_is_refused(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, claims: dict[str, Any]
) -> None:
    google.claims.update(claims)

    response = await sign_in(client, google)

    assert (response.status_code, response.json()["code"]) == (502, "provider_failed")
    assert "gmail.com" not in response.text
    await assert_nobody_signed_in(client, session)
    assert await number_of(session, Account) == 0


@pytest.mark.parametrize(
    "answer",
    [
        [],
        "text",
        {},
        {"id_token": None},
        {"id_token": "abc"},
        {"id_token": "a.b"},
        {"id_token": "a.W10.c"},
    ],
)
async def test_answer_without_an_id_token_is_refused(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, answer: Any
) -> None:
    google.answer = answer

    response = await sign_in(client, google)

    assert (response.status_code, response.json()["code"]) == (502, "provider_failed")
    await assert_nobody_signed_in(client, session)


@pytest.mark.parametrize(
    ("name", "saved"),
    [
        (" Invented\n\u2028Person\u0000 ", "Invented Person"),
        ("x" * 300, "x" * 200),
        (None, "Invented.Person"),
        (" ", "Invented.Person"),
    ],
)
async def test_name_from_google_is_made_to_fit(
    client: AsyncClient, google: FakeGoogle, name: str | None, saved: str
) -> None:
    google.claims["name"] = name

    assert (await sign_in(client, google)).json()["account"]["name"] == saved


async def test_without_settings_there_is_no_google(client: AsyncClient, app: FastAPI) -> None:
    app.dependency_overrides[get_providers] = lambda: {}

    offered = await client.get(f"{PATH}/providers")
    started = await client.post(PATH, json={"provider": "google"})

    assert offered.json() == {"providers": []}
    assert (started.status_code, started.json()["code"]) == (404, "not_found")


@pytest.mark.usefixtures("google")
async def test_configured_service_is_offered(client: AsyncClient) -> None:
    assert (await client.get(f"{PATH}/providers")).json() == {"providers": ["google"]}
    unknown = await client.post(PATH, json={"provider": "invented"})
    assert unknown.status_code == 422


async def test_owner_is_told_when_google_is_linked(
    client: AsyncClient,
    session: AsyncSession,
    google: FakeGoogle,
    outbox: Outbox,
    run_jobs: RunJobs,
) -> None:
    await make_account_with_password(session, email=GMAIL)
    await sign_in(client, google)
    await client.post(f"{PATH}/link", json={"email": GMAIL, "password": PASSWORD})
    assert not outbox.emails

    await run_jobs()

    (email,) = outbox.emails
    assert (email.to, email.subject) == (GMAIL, "Google was connected to your Sample Hub account")


async def test_link_is_refused_for_an_address_from_an_older_tab(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle
) -> None:
    await make_account_with_password(session, email=GMAIL)
    await sign_in(client, google)

    refused = await client.post(
        f"{PATH}/link", json={"email": "another@gmail.com", "password": PASSWORD}
    )

    assert refused.json()["code"] == "external_sign_in_ended"
    await assert_nobody_signed_in(client, session)


async def test_identity_that_got_an_account_while_the_code_was_awaited_opens_that_one(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, outbox: Outbox
) -> None:
    google.claims["email"] = FOREIGN
    await sign_in(client, google)
    account = await make_account(session)
    await make_external_account(session, account, subject=SUBJECT)

    confirmed = await client.post(f"{PATH}/confirmation", json={"code": outbox.last_code()})

    assert confirmed.json()["account"]["id"] == str(account.id)
    assert await number_of(session, Account) == 1


@pytest.mark.parametrize("is_own", [True, False])
async def test_identity_that_was_linked_in_another_browser_opens_only_its_account(
    client: AsyncClient, session: AsyncSession, google: FakeGoogle, is_own: bool
) -> None:
    account = await make_account_with_password(session, email=GMAIL)
    await sign_in(client, google)
    owner = account if is_own else await make_account(session)
    await make_external_account(session, owner, subject=SUBJECT)

    response = await client.post(f"{PATH}/link", json={"email": GMAIL, "password": PASSWORD})

    assert response.status_code == (200 if is_own else 410)
    assert await number_of(session, Event) == 0
