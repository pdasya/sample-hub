import asyncio

import pytest
from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.sign_in import service
from sample_hub_api.shared.auth import credentials
from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT, TooManyAttemptsError
from sample_hub_api.shared.db.accounts import SignInAttempts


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
                    session, "nobody@example.com", "invented-password", previous_token=None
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
