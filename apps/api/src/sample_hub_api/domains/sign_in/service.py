"""Signing in, with a limit on attempts.

Neither sessions nor attempts write events: they are not data of the group.
"""

import hashlib
import math
from datetime import timedelta

from sqlalchemy import Interval, case, delete, func, or_, select, type_coerce
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.passwords import check_password
from sample_hub_api.shared.auth.sessions import (
    delete_expired_sessions,
    end_session,
    start_session,
)
from sample_hub_api.shared.db.accounts import Account, AccountPassword, SignInAttempts

MAX_ATTEMPTS = 10
ATTEMPTS_WINDOW = timedelta(minutes=15)


class WrongCredentialsError(Exception):
    """Says neither whether the address has an account nor whether that account has a password."""


class TooManyAttemptsError(Exception):
    def __init__(self, retry_after_s: int) -> None:
        super().__init__("Too many attempts to sign in with this address")
        self.retry_after_s = retry_after_s


async def sign_in(
    session: AsyncSession, email: str, password: str, *, previous_token: str | None
) -> tuple[Account, str]:
    """Returns the account and the token of a new session, which replaces the previous one."""
    email_hash = hashlib.sha256(email.lower().encode()).digest()
    await _count_attempt(session, email_hash)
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

    await session.execute(
        delete(SignInAttempts).where(
            or_(SignInAttempts.email_hash == email_hash, SignInAttempts.resets_at <= func.now())
        )
    )
    await delete_expired_sessions(session)
    if previous_token:
        await end_session(session, previous_token)
    token = await start_session(session, account.id)
    await session.commit()
    return account, token


async def sign_out(session: AsyncSession, token: str) -> None:
    await end_session(session, token)
    await session.commit()


async def _count_attempt(session: AsyncSession, email_hash: bytes) -> None:
    """Runs before the password is checked, so simultaneous attempts cannot pass the limit."""
    is_over = SignInAttempts.resets_at <= func.now()
    attempts, remaining = (
        await session.execute(
            insert(SignInAttempts)
            .values(email_hash=email_hash, attempts=1, resets_at=func.now() + ATTEMPTS_WINDOW)
            .on_conflict_do_update(
                index_elements=[SignInAttempts.email_hash],
                set_={
                    "attempts": case((is_over, 1), else_=SignInAttempts.attempts + 1),
                    "resets_at": case(
                        (is_over, func.now() + ATTEMPTS_WINDOW), else_=SignInAttempts.resets_at
                    ),
                },
            )
            .returning(
                SignInAttempts.attempts,
                type_coerce(SignInAttempts.resets_at - func.now(), Interval),
            )
        )
    ).one()
    if attempts > MAX_ATTEMPTS:
        # Not committed, so attempts during the block neither count nor prolong it.
        raise TooManyAttemptsError(math.ceil(remaining.total_seconds()))
