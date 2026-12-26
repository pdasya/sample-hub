import asyncio

import pytest
from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.sign_in import service
from sample_hub_api.shared.auth import credentials
from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT, TooManyAttemptsError
from sample_hub_api.shared.auth.known_browsers import remember_browser
from sample_hub_api.shared.auth.tokens import BrowserTokens
from sample_hub_api.shared.db.accounts import Account, KnownBrowser, SignInAttempts
from tests.factories import make_account_with_password


async def test_simultaneous_attempts_do_not_pass_the_limit(
    database_url: URL, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(*_: object) -> bool:
        return False

    monkeypatch.setattr(credentials, "check_password", refuse)
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    async def attempt() -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await service.sign_in(
                    session, "nobody@example.com", "invented-password", BrowserTokens()
                )
            except (credentials.WrongCredentialsError, TooManyAttemptsError) as error:
                return type(error).__name__
        return "signed in"

    # Each attempt has its own connection, so its rows are committed and removed here.
    try:
        results = await asyncio.gather(*(attempt() for _ in range(SIGN_IN_LIMIT.max_attempts + 5)))
        async with AsyncSession(engine) as session:
            stored = (await session.scalars(select(SignInAttempts.attempts))).one()
    finally:
        async with AsyncSession(engine) as session:
            await session.execute(delete(SignInAttempts))
            await session.commit()
        await engine.dispose()

    assert results.count("WrongCredentialsError") == SIGN_IN_LIMIT.max_attempts
    assert results.count("TooManyAttemptsError") == 5
    assert stored == SIGN_IN_LIMIT.max_attempts


async def test_simultaneous_attempts_of_a_known_browser_do_not_pass_its_limit(
    database_url: URL, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def refuse(*_: object) -> bool:
        return False

    monkeypatch.setattr(credentials, "check_password", refuse)
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            account = await make_account_with_password(session)
            known = await remember_browser(session, account.id, ())
            await session.commit()

        async def attempt() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                try:
                    await service.sign_in(
                        session, account.email, "invented-password", BrowserTokens(known=known)
                    )
                except (credentials.WrongCredentialsError, TooManyAttemptsError) as error:
                    return type(error).__name__
            return "signed in"

        results = await asyncio.gather(*(attempt() for _ in range(SIGN_IN_LIMIT.max_attempts + 5)))
        async with AsyncSession(engine) as session:
            stored = (await session.scalars(select(KnownBrowser.attempts))).one()
            of_strangers = (await session.scalars(select(SignInAttempts.attempts))).all()
    finally:
        async with AsyncSession(engine) as session:
            for table in (SignInAttempts, Account):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()

    assert results.count("WrongCredentialsError") == SIGN_IN_LIMIT.max_attempts
    assert results.count("TooManyAttemptsError") == 5
    assert stored == SIGN_IN_LIMIT.max_attempts
    assert of_strangers == []
