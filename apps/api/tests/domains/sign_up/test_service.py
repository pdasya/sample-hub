import asyncio
from collections import Counter

import pytest
from sqlalchemy import URL, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.sign_up import service
from sample_hub_api.shared.auth.codes import MAX_CODE_ATTEMPTS, CodeExpiredError, WrongCodeError
from sample_hub_api.shared.auth.tokens import BrowserTokens
from sample_hub_api.shared.db.accounts import EmailAttempts, SignUp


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
            sign_up_id, _ = await service.start_sign_up(
                session, "Invented Person", "person@example.com", "Invented-Password-1"
            )

        async def guess() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                try:
                    await service.confirm_sign_up(session, sign_up_id, "000000", BrowserTokens())
                except (WrongCodeError, CodeExpiredError) as error:
                    return type(error).__name__
            return "signed up"

        results = Counter(await asyncio.gather(*(guess() for _ in range(MAX_CODE_ATTEMPTS + 5))))
    finally:
        async with AsyncSession(engine) as session:
            await session.execute(delete(SignUp))
            await session.execute(delete(EmailAttempts))
            await session.commit()
        await engine.dispose()

    assert results == {"WrongCodeError": MAX_CODE_ATTEMPTS, "CodeExpiredError": 5}


async def test_code_that_was_replaced_during_the_check_is_refused(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_up_id, _ = await service.start_sign_up(
        session, "Invented Person", "person@example.com", "Invented-Password-1"
    )

    async def accept_late(*_: object) -> bool:
        await service.renew_code(session, sign_up_id)
        return True

    monkeypatch.setattr(service, "check_password", accept_late)

    with pytest.raises(CodeExpiredError):
        await service.confirm_sign_up(session, sign_up_id, "000000", BrowserTokens())
    assert await session.scalar(select(func.count()).select_from(SignUp)) == 1


async def test_no_code_is_sent_for_a_sign_up_that_just_ended(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_up_id, _ = await service.start_sign_up(
        session, "Invented Person", "person@example.com", "Invented-Password-1"
    )

    async def confirm_meanwhile(_: str) -> str:
        await session.execute(delete(SignUp))
        return "$argon2id$invented"

    monkeypatch.setattr(service, "hash_in_thread", confirm_meanwhile)

    with pytest.raises(service.SignUpNotFoundError):
        await service.renew_code(session, sign_up_id)
