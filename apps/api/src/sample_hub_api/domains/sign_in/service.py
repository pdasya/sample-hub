"""Signing in, with a limit on attempts.

Neither sessions nor attempts write events: they are not data of the group.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT, count_attempt, delete_attempts
from sample_hub_api.shared.auth.passwords import check_password
from sample_hub_api.shared.auth.sessions import (
    delete_expired_sessions,
    end_session,
    start_session,
)
from sample_hub_api.shared.db.accounts import Account, AccountPassword


class WrongCredentialsError(Exception):
    """Says neither whether the address has an account nor whether that account has a password."""


async def sign_in(
    session: AsyncSession, email: str, password: str, *, previous_token: str | None
) -> tuple[Account, str]:
    """Returns the account and the token of a new session, which replaces the previous one."""
    await count_attempt(session, SIGN_IN_LIMIT, email)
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
    # The password can have been replaced during the check. The lock makes a change that comes now
    # wait, so that it also ends the session that starts here.
    current_id = await session.scalar(
        select(AccountPassword.id)
        .where(
            AccountPassword.account_id == account.id, AccountPassword.password_hash == password_hash
        )
        .with_for_update(read=True)
    )
    if current_id is None:
        raise WrongCredentialsError

    await delete_attempts(session, SIGN_IN_LIMIT, email)
    await delete_expired_sessions(session)
    if previous_token:
        await end_session(session, previous_token)
    token = await start_session(session, account.id)
    await session.commit()
    return account, token


async def sign_out(session: AsyncSession, token: str) -> None:
    await end_session(session, token)
    await session.commit()
