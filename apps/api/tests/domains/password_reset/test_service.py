import asyncio
from collections import Counter
from uuid import UUID

import pytest
from sqlalchemy import URL, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.password_reset import service
from sample_hub_api.domains.sign_in import service as sign_in_service
from sample_hub_api.shared.auth import credentials, sessions
from sample_hub_api.shared.auth.codes import MAX_CODE_ATTEMPTS, CodeExpiredError, WrongCodeError
from sample_hub_api.shared.auth.sessions import start_session
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountPassword,
    AccountSession,
    EmailAttempts,
    PasswordReset,
    PasswordResetAttempts,
    SignInAttempts,
)
from tests.factories import PASSWORD, make_account_with_password

NEW_PASSWORD = "another invented phrase"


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
                        session, reset_id, "000000", NEW_PASSWORD, previous_token=None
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
            session, reset_id, "000000", NEW_PASSWORD, previous_token=None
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
        await sign_in_service.sign_in(session, account.email, PASSWORD, previous_token=None)
    assert await session.scalar(select(func.count()).select_from(AccountSession)) == 0


async def test_change_waits_for_a_sign_in_with_the_old_password_and_ends_its_session(
    database_url: URL, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    is_locked, may_finish = asyncio.Event(), asyncio.Event()

    async def start_late(session: AsyncSession, account_id: UUID) -> str:
        is_locked.set()
        await may_finish.wait()
        return await start_session(session, account_id)

    monkeypatch.setattr(sessions, "start_session", start_late)
    monkeypatch.setattr(service, "new_code", lambda: "482913")

    async def sign_in(email: str) -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await sign_in_service.sign_in(session, email, PASSWORD, previous_token=None)

    # Two connections, so the rows are committed. An account with an event cannot be deleted by the
    # API, so the change stops before its commit, after it has deleted the sessions.
    seen: list[int] = []

    async def count_sessions(session: AsyncSession, account_id: object) -> str:
        seen.append(await session.scalar(select(func.count()).select_from(AccountSession)) or 0)
        raise WrongCodeError

    monkeypatch.setattr(service, "start_session", count_sessions)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            account = await make_account_with_password(session)
            await session.commit()
            reset_id, _ = await service.start_password_reset(session, account.email)

        async def change() -> None:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                with pytest.raises(WrongCodeError):
                    await service.finish_password_reset(
                        session, reset_id, "482913", NEW_PASSWORD, previous_token=None
                    )

        signing_in = asyncio.create_task(sign_in(account.email))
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
                Account,
            ):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert not done
    assert seen == [0]
