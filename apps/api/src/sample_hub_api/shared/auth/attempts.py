"""Limits on attempts with one email address.

They write no events: they are not data of the group.
"""

import hashlib
import math
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import Interval, case, delete, func, or_, type_coerce
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import (
    EmailAttempts,
    PasswordResetAttempts,
    SignInAttempts,
)


class TooManyAttemptsError(Exception):
    def __init__(self, retry_after_s: int) -> None:
        super().__init__("Too many attempts with this address")
        self.retry_after_s = retry_after_s


@dataclass(frozen=True, slots=True)
class Limit:
    table: type[SignInAttempts | EmailAttempts | PasswordResetAttempts]
    max_attempts: int
    window: timedelta


SIGN_IN_LIMIT = Limit(SignInAttempts, max_attempts=10, window=timedelta(minutes=15))
EMAIL_LIMIT = Limit(EmailAttempts, max_attempts=5, window=timedelta(hours=1))


def _hash_email(email: str) -> bytes:
    return hashlib.sha256(email.lower().encode()).digest()


async def count_attempt(session: AsyncSession, limit: Limit, email: str) -> None:
    """Counts first and is then committed by the caller, before the action that it limits.

    So simultaneous attempts cannot pass the limit.
    """
    table = limit.table
    is_over = table.resets_at <= func.now()
    attempts, remaining = (
        await session.execute(
            insert(table)
            .values(email_hash=_hash_email(email), attempts=1, resets_at=func.now() + limit.window)
            .on_conflict_do_update(
                index_elements=[table.email_hash],
                set_={
                    "attempts": case((is_over, 1), else_=table.attempts + 1),
                    "resets_at": case((is_over, func.now() + limit.window), else_=table.resets_at),
                },
            )
            .returning(table.attempts, type_coerce(table.resets_at - func.now(), Interval))
        )
    ).one()
    if attempts > limit.max_attempts:
        # Not committed, so attempts during the block neither count nor prolong it.
        raise TooManyAttemptsError(math.ceil(remaining.total_seconds()))


async def delete_attempts(session: AsyncSession, limit: Limit, email: str | None = None) -> None:
    """Deletes the counts that are over, and the one of this address in any case."""
    table = limit.table
    is_over = table.resets_at <= func.now()
    condition = or_(is_over, table.email_hash == _hash_email(email)) if email else is_over
    await session.execute(delete(table).where(condition))


async def count_email(session: AsyncSession, email: str) -> None:
    """Call it before every email that anyone can have sent to an address. It commits."""
    # Many providers deliver "a.b+x@" and "ab@" to one mailbox. Where they are two mailboxes, these
    # only share the count.
    local, _, domain = email.partition("@")
    mailbox = f"{local.partition('+')[0].replace('.', '')}@{domain}"
    await count_attempt(session, EMAIL_LIMIT, mailbox)
    await session.commit()
