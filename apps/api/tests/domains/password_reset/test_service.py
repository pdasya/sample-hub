import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable
from uuid import UUID

import pytest
from pydantic import SecretStr
from sqlalchemy import URL, Select, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.external_sign_in import service as external_service
from sample_hub_api.domains.external_sign_in.providers import FlowSecrets, Identity, ProviderClient
from sample_hub_api.domains.password_reset import service
from sample_hub_api.domains.sign_in import service as sign_in_service
from sample_hub_api.shared.auth import credentials, sessions
from sample_hub_api.shared.auth.codes import MAX_CODE_ATTEMPTS, CodeExpiredError, WrongCodeError
from sample_hub_api.shared.auth.sessions import start_session
from sample_hub_api.shared.auth.tokens import BrowserTokens
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountPassword,
    AccountSession,
    EmailAttempts,
    ExternalAccount,
    ExternalSignIn,
    PasswordReset,
    PasswordResetAttempts,
    Provider,
    SignInAttempts,
)
from tests.factories import PASSWORD, make_account_with_password, make_external_account

EMAIL = "person@example.com"
NEW_PASSWORD = "another invented phrase"
SUBJECT = "100000000000000000001"


async def test_simultaneous_guesses_do_not_pass_the_limit(
    database_url: URL, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(*_: object) -> bool:
        return False

    monkeypatch.setattr(service, "check_password", refuse)
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    # Each guess has its own connection, so its rows are committed and removed here.
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            reset_id, _ = await service.start_password_reset(session, "person@example.com")

        async def guess() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                try:
                    await service.finish_password_reset(
                        session, reset_id, "000000", NEW_PASSWORD, BrowserTokens()
                    )
                except (WrongCodeError, CodeExpiredError) as error:
                    return type(error).__name__
            return "changed"

        results = Counter(await asyncio.gather(*(guess() for _ in range(MAX_CODE_ATTEMPTS + 5))))
    finally:
        async with AsyncSession(engine) as session:
            for table in (PasswordReset, PasswordResetAttempts, EmailAttempts):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert results == {"WrongCodeError": MAX_CODE_ATTEMPTS, "CodeExpiredError": 5}


async def test_code_that_was_used_during_the_check_is_refused(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = await make_account_with_password(session)
    old_hash = await session.scalar(select(AccountPassword.password_hash))
    reset_id, _ = await service.start_password_reset(session, account.email)

    async def accept_late(*_: object) -> bool:
        await session.execute(delete(PasswordReset))
        return True

    monkeypatch.setattr(service, "check_password", accept_late)

    with pytest.raises(CodeExpiredError):
        await service.finish_password_reset(
            session, reset_id, "000000", NEW_PASSWORD, BrowserTokens()
        )
    assert await session.scalar(select(AccountPassword.password_hash)) == old_hash


async def test_password_that_was_replaced_during_the_check_does_not_sign_in(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = await make_account_with_password(session)

    async def accept_late(*_: object) -> bool:
        await session.execute(update(AccountPassword).values(password_hash="$argon2id$invented"))
        return True

    monkeypatch.setattr(credentials, "check_password", accept_late)

    with pytest.raises(credentials.WrongCredentialsError):
        await sign_in_service.sign_in(session, account.email, PASSWORD, BrowserTokens())
    assert await session.scalar(select(func.count()).select_from(AccountSession)) == 0


class FakeGoogle(ProviderClient):
    """Says that everyone is the person whose account is linked."""

    async def identify(self, code: str, secrets: FlowSecrets) -> Identity:
        return Identity(
            subject=SUBJECT, name="Invented Person", email=EMAIL, is_email_confirmed=True
        )


GOOGLE = FakeGoogle(
    client_id="invented",
    client_secret=SecretStr("invented"),
    redirect_uri="https://hub.example.com/sign-in/google",
    authorization_endpoint="https://google.example.com",
    token_endpoint="https://google.example.com",
    issuers=frozenset(),
)


async def sign_in_with_password(session: AsyncSession) -> None:
    await sign_in_service.sign_in(session, EMAIL, PASSWORD, BrowserTokens())


async def sign_in_with_google(session: AsyncSession) -> object:
    _, token = await external_service.start(session, Provider.GOOGLE, GOOGLE)
    return await external_service.take_answer(
        session,
        {Provider.GOOGLE: GOOGLE},
        token=token,
        provider=Provider.GOOGLE,
        code="invented",
        state=FlowSecrets(token).state,
        browser=BrowserTokens(),
    )


@pytest.mark.parametrize("sign_in", [sign_in_with_password, sign_in_with_google])
async def test_change_waits_for_a_sign_in_that_is_under_way_and_ends_its_session(
    database_url: URL,
    monkeypatch: pytest.MonkeyPatch,
    sign_in: Callable[[AsyncSession], Awaitable[object]],
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    is_locked, may_finish = asyncio.Event(), asyncio.Event()

    async def start_late(session: AsyncSession, account_id: UUID) -> str:
        is_locked.set()
        await may_finish.wait()
        return await start_session(session, account_id)

    monkeypatch.setattr(sessions, "start_session", start_late)
    monkeypatch.setattr(service, "new_code", lambda: "482913")

    async def sign_in_elsewhere() -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await sign_in(session)

    # Two connections, so the rows are committed. An account with an event cannot be deleted by the
    # API, so the change stops before its commit, after it has deleted the sessions.
    seen: list[int] = []

    async def count_sessions(session: AsyncSession, *_: object) -> None:
        seen.append(await session.scalar(select(func.count()).select_from(AccountSession)) or 0)
        raise WrongCodeError

    monkeypatch.setattr(service, "replace_session", count_sessions)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            account = await make_account_with_password(session, email=EMAIL)
            await make_external_account(session, account, subject=SUBJECT)
            await session.commit()
            reset_id, _ = await service.start_password_reset(session, account.email)

        async def change() -> None:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                with pytest.raises(WrongCodeError):
                    await service.finish_password_reset(
                        session, reset_id, "482913", NEW_PASSWORD, BrowserTokens()
                    )

        signing_in = asyncio.create_task(sign_in_elsewhere())
        await asyncio.wait_for(is_locked.wait(), timeout=10)
        changing = asyncio.create_task(change())
        done, _ = await asyncio.wait({changing}, timeout=1)
        may_finish.set()
        await asyncio.gather(signing_in, changing)
    finally:
        async with AsyncSession(engine) as session:
            for table in (
                PasswordReset,
                PasswordResetAttempts,
                EmailAttempts,
                SignInAttempts,
                ExternalSignIn,
                Account,
            ):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert not done
    assert seen == [0]


async def test_google_that_a_new_password_disconnects_meanwhile_does_not_sign_in(
    database_url: URL,
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    async def sign_in_elsewhere() -> object:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            return await sign_in_with_google(session)

    # Two connections, so the rows are committed.
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            account = await make_account_with_password(session, email=EMAIL)
            await make_external_account(session, account, subject=SUBJECT)
            await session.commit()

            # What a change does, without its event: an account with one cannot be deleted here.
            await session.execute(select(AccountPassword.id).with_for_update())
            await session.execute(delete(ExternalAccount))
            signing_in = asyncio.create_task(sign_in_elsewhere())
            done, _ = await asyncio.wait({signing_in}, timeout=1)
            await session.commit()
            result = await signing_in
            number_of_sessions = await session.scalar(
                select(func.count()).select_from(AccountSession)
            )
    finally:
        async with AsyncSession(engine) as session:
            for table in (ExternalSignIn, Account):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert not done
    assert result == external_service.AddressTaken(email=EMAIL, has_password=True)
    assert number_of_sessions == 0


async def test_google_that_moves_to_another_account_meanwhile_waits_for_the_lock_of_that_one(
    database_url: URL,
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    async def sign_in_elsewhere() -> object:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            return await sign_in_with_google(session)

    def lock_password(account: Account) -> Select[UUID]:
        return (
            select(AccountPassword.id)
            .where(AccountPassword.account_id == account.id)
            .with_for_update()
        )

    try:
        async with (
            AsyncSession(engine, expire_on_commit=False) as session,
            AsyncSession(engine, expire_on_commit=False) as other_session,
        ):
            account = await make_account_with_password(session, email=EMAIL)
            other = await make_account_with_password(session, email="other@example.com")
            await make_external_account(session, account, subject=SUBJECT)
            await session.commit()

            await other_session.execute(lock_password(other))
            await session.execute(lock_password(account))
            await session.execute(delete(ExternalAccount))
            await make_external_account(session, other, subject=SUBJECT)
            signing_in = asyncio.create_task(sign_in_elsewhere())
            done_before_first, _ = await asyncio.wait({signing_in}, timeout=1)
            await session.commit()
            done_before_other, _ = await asyncio.wait({signing_in}, timeout=1)
            await other_session.commit()
            await signing_in
            signed_in = (await session.scalars(select(AccountSession.account_id))).all()
    finally:
        async with AsyncSession(engine) as session:
            for table in (ExternalSignIn, Account):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert not done_before_first
    assert not done_before_other
    assert signed_in == [other.id]
