"""Signing in, with a limit on attempts.

Neither sessions nor attempts write events: they are not data of the group.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import Limit, count_attempt, delete_attempts
from sample_hub_api.shared.auth.passwords import check_password
from sample_hub_api.shared.auth.sessions import (
    delete_expired_sessions,
    end_session,
    start_session,
)
from sample_hub_api.shared.db.accounts import Account, AccountPassword, SignInAttempts

MAX_ATTEMPTS = 10
ATTEMPTS_WINDOW = timedelta(minutes=15)
_LIMIT = Limit(SignInAttempts, MAX_ATTEMPTS, ATTEMPTS_WINDOW)


class WrongCredentialsError(Exception):
    """Says neither whether the address has an account nor whether that account has a password."""


async def sign_in(
    session: AsyncSession, email: str, password: str, *, previous_token: str | None
) -> tuple[Account, str]:
    """Returns the account and the token of a new session, which replaces the previous one."""
    await count_attempt(session, _LIMIT, email)
    found = (
        await session.execute(
            select(Account, AccountPassword.password_hash)
            .outerjoin(AccountPassword, AccountPassword.account_id == Account.id)
            .where(func.lower(Account.email) == email.lower())
        )
    ).one_or_none()
    # Before the slow check: the attempt counts whatever happens next, and no connection waits.
    await session.commit()

    account, password_hash = found or (None, None)
    is_correct = await check_password(password, password_hash)
    if account is None or not is_correct:
        raise WrongCredentialsError

    await delete_attempts(session, _LIMIT, email)
    await delete_expired_sessions(session)
    if previous_token:
        await end_session(session, previous_token)
    token = await start_session(session, account.id)
    await session.commit()
    return account, token


async def sign_out(session: AsyncSession, token: str) -> None:
    await end_session(session, token)
    await session.commit()
