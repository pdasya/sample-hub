"""Signing in with ORCID, which sends no address. The stand-in answers instead of its token
endpoint. What is the same as with Google is tested in `test_router.py`.
"""

import base64
import json
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.external_sign_in import providers, service
from sample_hub_api.domains.external_sign_in.providers import orcid_client
from sample_hub_api.domains.external_sign_in.router import get_providers
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT
from sample_hub_api.shared.auth.passwords import hash_in_thread
from sample_hub_api.shared.db.accounts import Account, ExternalAccount, Provider
from tests.conftest import Outbox, RunJobs
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_external_account,
)

PATH = "/api/external-sign-in"
# Invented. ORCID gives out no identifiers of this range.
SUBJECT = "0000-0000-0000-0000"
EMAIL = "invented.person@example.com"
PERSON = {"name": "Invented Person", "email": EMAIL}


class FakeOrcid:
    def __init__(self) -> None:
        self.name: Any = "Invented Person"
        self.claims: dict[str, Any] = {
            "iss": "https://orcid.org",
            "aud": "invented-client",
            "sub": SUBJECT,
            "exp": int(time.time()) + 3600,
        }
        self.query: dict[str, str] = {}

    def exchange(self, _: str, __: dict[str, str]) -> Any:
        claims = {"nonce": self.query["nonce"], **self.claims}
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
        return {"orcid": SUBJECT, "name": self.name, "id_token": f"e30.{payload}.invented"}


def connect(app: FastAPI, *, is_sandbox: bool = False) -> None:
    client = orcid_client(
        "invented-client",
        SecretStr("invented-secret"),
        web_url="https://hub.example.com",
        is_sandbox=is_sandbox,
    )
    app.dependency_overrides[get_providers] = lambda: {Provider.ORCID: client}


@pytest.fixture
def orcid(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> FakeOrcid:
    fake = FakeOrcid()
    connect(app)
    monkeypatch.setattr(providers, "_post_form", fake.exchange)
    return fake


async def sign_in(client: AsyncClient, orcid: FakeOrcid) -> Response:
    started = await client.post(PATH, json={"provider": "orcid"})
    query = parse_qs(urlsplit(started.json()["authorization_url"]).query)
    orcid.query = {name: values[0] for name, values in query.items()}
    answer = {"provider": "orcid", "code": "invented-code", "state": orcid.query["state"]}
    return await client.post(f"{PATH}/answer", json=answer)


async def enter(client: AsyncClient, **changes: str) -> Response:
    return await client.post(f"{PATH}/address", json={**PERSON, **changes})


async def confirm(client: AsyncClient, code: str) -> Response:
    return await client.post(f"{PATH}/confirmation", json={"code": code})


async def number_of_accounts(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(Account)) or 0


async def test_new_person_enters_an_address_and_confirms_it_once(
    client: AsyncClient, session: AsyncSession, orcid: FakeOrcid, outbox: Outbox
) -> None:
    answered = await sign_in(client, orcid)
    assert answered.json() == {"step": "enter_address", "name": "Invented Person"}
    assert not outbox.emails

    entered = await enter(client)
    assert entered.json() == {"step": "enter_code", "email": EMAIL}
    assert "signed in with ORCID" in outbox.emails[0].as_text()
    assert await number_of_accounts(session) == 0

    confirmed = await confirm(client, outbox.last_code())
    account = confirmed.json()["account"]
    assert (account["name"], account["email"]) == ("Invented Person", EMAIL)
    assert (await client.get("/api/session")).json() == account
    linked = (await session.scalars(select(ExternalAccount))).one()
    assert (linked.provider, linked.subject) == ("orcid", SUBJECT)

    client.cookies.clear()
    again = await sign_in(client, orcid)
    assert again.json() == {"step": "signed_in", "account": account}
    assert len(outbox.emails) == 1


async def test_orcid_is_asked_only_who_the_person_is(client: AsyncClient, orcid: FakeOrcid) -> None:
    await sign_in(client, orcid)

    assert orcid.query["scope"] == "openid"
    assert orcid.query["redirect_uri"] == "https://hub.example.com/sign-in/orcid"
    # Nobody gets into the account of the person who used the browser before.
    assert orcid.query["prompt"] == "login"


@pytest.mark.parametrize("hidden", [None, "", " "])
async def test_person_who_hides_the_name_enters_it(
    client: AsyncClient, orcid: FakeOrcid, outbox: Outbox, hidden: str | None
) -> None:
    orcid.name = hidden

    assert (await sign_in(client, orcid)).json() == {"step": "enter_address", "name": None}
    assert (await enter(client, name=" ")).status_code == 422
    await enter(client, name="Another Name")

    confirmed = await confirm(client, outbox.last_code())
    assert confirmed.json()["account"]["name"] == "Another Name"


async def test_address_of_an_account_is_linked_only_with_its_password(
    client: AsyncClient,
    session: AsyncSession,
    orcid: FakeOrcid,
    outbox: Outbox,
    run_jobs: RunJobs,
) -> None:
    account = await make_account_with_password(session, email=EMAIL)
    await sign_in(client, orcid)

    # Nothing here tells that the address has an account.
    assert (await enter(client)).json() == {"step": "enter_code", "email": EMAIL}
    confirmed = await confirm(client, outbox.last_code())
    assert confirmed.json() == {"step": "link_account", "email": EMAIL, "has_password": True}
    linked = await client.post(f"{PATH}/link", json={"email": EMAIL, "password": PASSWORD})

    assert linked.json()["account"]["id"] == str(account.id)
    await run_jobs()
    assert outbox.emails[-1].subject == "ORCID was connected to your Sample Hub account"
    client.cookies.clear()
    assert (await sign_in(client, orcid)).json()["step"] == "signed_in"


async def test_code_for_an_earlier_address_does_not_confirm_a_later_one(
    client: AsyncClient, session: AsyncSession, orcid: FakeOrcid, outbox: Outbox
) -> None:
    await sign_in(client, orcid)
    await enter(client, email="typo@example.com")
    earlier = outbox.last_code()
    await enter(client)

    assert (await confirm(client, earlier)).json()["code"] == "wrong_code"
    assert await number_of_accounts(session) == 0

    confirmed = await confirm(client, outbox.last_code())
    assert confirmed.json()["account"]["email"] == EMAIL


async def test_refused_address_leaves_the_earlier_one_and_its_code(
    client: AsyncClient, orcid: FakeOrcid, outbox: Outbox
) -> None:
    await sign_in(client, orcid)
    for _ in range(EMAIL_LIMIT.max_attempts):
        await enter(client, email="full@example.com")
    await enter(client)

    refused = await enter(client, email="full@example.com")

    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_attempts")
    confirmed = await confirm(client, outbox.last_code())
    assert confirmed.json()["account"]["email"] == EMAIL


async def test_code_of_an_address_that_is_replaced_while_it_is_sent_is_not_saved(
    client: AsyncClient,
    session: AsyncSession,
    orcid: FakeOrcid,
    outbox: Outbox,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await sign_in(client, orcid)

    async def hash_late(code: str) -> str:
        monkeypatch.setattr(service, "hash_in_thread", hash_in_thread)
        await enter(client)
        return await hash_in_thread(code)

    monkeypatch.setattr(service, "hash_in_thread", hash_late)
    refused = await enter(client, email="another@example.com")

    assert (refused.status_code, refused.json()["code"]) == (410, "external_sign_in_ended")
    assert [email.to for email in outbox.emails] == [EMAIL]
    confirmed = await confirm(client, outbox.last_code())
    assert confirmed.json()["account"]["email"] == EMAIL
    assert await number_of_accounts(session) == 1


async def test_address_is_taken_only_after_the_answer_and_until_it_is_confirmed(
    client: AsyncClient, session: AsyncSession, orcid: FakeOrcid, outbox: Outbox
) -> None:
    without_a_start = await enter(client)
    await client.post(PATH, json={"provider": "orcid"})
    without_an_answer = await enter(client)
    await make_account(session, email=EMAIL)
    await sign_in(client, orcid)
    without_an_address = await client.post(f"{PATH}/code")
    await enter(client)
    await confirm(client, outbox.last_code())
    after_the_code = await enter(client, email="another@example.com")

    for refused in (without_a_start, without_an_answer, without_an_address, after_the_code):
        assert (refused.status_code, refused.json()["code"]) == (410, "external_sign_in_ended")
    assert len(outbox.emails) == 1


async def test_answer_of_the_sandbox_is_refused(client: AsyncClient, orcid: FakeOrcid) -> None:
    orcid.claims["iss"] = "https://sandbox.orcid.org"

    assert (await sign_in(client, orcid)).json()["code"] == "provider_failed"


async def test_same_identifier_in_the_sandbox_is_another_person(
    client: AsyncClient, session: AsyncSession, app: FastAPI, orcid: FakeOrcid, outbox: Outbox
) -> None:
    account = await make_account(session)
    await make_external_account(session, account, provider="orcid", subject=SUBJECT)
    connect(app, is_sandbox=True)
    orcid.claims["iss"] = "https://sandbox.orcid.org"

    assert (await sign_in(client, orcid)).json()["step"] == "enter_address"
    await enter(client)
    await confirm(client, outbox.last_code())

    subjects = await session.scalars(select(ExternalAccount.subject))
    assert set(subjects) == {SUBJECT, f"sandbox:{SUBJECT}"}
