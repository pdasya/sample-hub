"""Resetting a forgotten password.

An address without an account goes through the same steps, with the same answers and the same work.
It only gets no email. An account without a password gets one that says how it signs in.

Requests write no events: the address may belong to a stranger. The changed password writes one.
"""

from datetime import timedelta
from typing import NoReturn
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.password_reset.emails import code_email, no_password_email
from sample_hub_api.domains.password_reset.worker import send_changed_notice
from sample_hub_api.shared.auth.accounts import describe_external_account, find_sign_in_ways
from sample_hub_api.shared.auth.attempts import (
    EMAIL_LIMIT,
    SIGN_IN_LIMIT,
    Limit,
    check_attempts_left,
    count_attempt,
    count_email,
    delete_attempts,
)
from sample_hub_api.shared.auth.codes import (
    CODE_LIFETIME,
    CODE_LIFETIME_MINUTES,
    MAX_CODE_ATTEMPTS,
    CodeExpiredError,
    WrongCodeError,
    new_code,
)
from sample_hub_api.shared.auth.known_browsers import forget_all_browsers
from sample_hub_api.shared.auth.passwords import (
    PasswordWeakness,
    check_password,
    find_password_weakness,
    hash_in_thread,
)
from sample_hub_api.shared.auth.sessions import (
    delete_expired_sessions,
    end_all_sessions,
    replace_session,
)
from sample_hub_api.shared.auth.tokens import BrowserTokens, SignedInTokens
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountPassword,
    ExternalAccount,
    PasswordReset,
    PasswordResetAttempts,
)
from sample_hub_api.shared.email.content import Email
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.jobs import queue_job

# A guessed code opens someone's account. The limits on emails and on each code alone would allow
# 25 guesses an hour, a chance of 20 % within a year.
CODES_LIMIT = Limit(PasswordResetAttempts, max_attempts=10, window=timedelta(days=1))


class WeakPasswordError(Exception):
    def __init__(self, weakness: PasswordWeakness) -> None:
        super().__init__(weakness.value)
        self.weakness = weakness


async def start_password_reset(session: AsyncSession, email: str) -> tuple[UUID, Email | None]:
    """Returns the id of the reset and the email to send, if there is an account to send it to."""
    # Before the email is counted. The answer is the same without an account.
    await check_attempts_left(session, CODES_LIMIT, email)
    await count_email(session, email)
    await session.commit()
    code = new_code()
    code_hash = await hash_in_thread(code)

    await session.execute(delete(PasswordReset).where(PasswordReset.code_expires_at <= func.now()))
    await delete_attempts(session, EMAIL_LIMIT)
    await delete_attempts(session, CODES_LIMIT)
    reset = PasswordReset(
        email=email, code_hash=code_hash, code_expires_at=func.now() + CODE_LIFETIME
    )
    session.add(reset)
    ways = await find_sign_in_ways(session, email)
    await session.commit()
    if ways is None:
        return reset.id, None
    if not ways.has_password:
        return reset.id, no_password_email(ways.email, ways.as_text())
    return reset.id, code_email(ways.email, code, valid_minutes=CODE_LIFETIME_MINUTES)


async def finish_password_reset(
    session: AsyncSession, reset_id: UUID, code: str, password: str, browser: BrowserTokens
) -> tuple[Account, SignedInTokens]:
    """Changes the password, disconnects other services such as Google, ends all sessions of the
    account, forgets its known browsers and signs in to it.

    Returns the account and the new tokens of this browser. A job tells the owner by email.
    """
    email, code_hash = await _count_code(session, reset_id, password)
    if not await check_password(code, code_hash):
        await _refuse_wrong_code(session, email)
    password_hash = await hash_in_thread(password)

    found = (
        await session.execute(
            select(Account, AccountPassword)
            .join(AccountPassword, AccountPassword.account_id == Account.id)
            .where(func.lower(Account.email) == email.lower())
            .with_for_update(of=AccountPassword)
        )
    ).one_or_none()
    if found is None:
        # The code was guessed. The answers go on as for any wrong code.
        await _refuse_wrong_code(session, email)
    account, stored_password = found
    # The code can have been used while it was checked.
    used_id = await session.scalar(
        delete(PasswordReset).where(PasswordReset.id == reset_id).returning(PasswordReset.id)
    )
    if used_id is None:
        raise CodeExpiredError
    # No other code that was sent to this address changes the password again.
    await session.execute(
        delete(PasswordReset).where(func.lower(PasswordReset.email) == email.lower())
    )

    stored_password.password_hash = password_hash
    record_event(
        session,
        actor_id=account.id,
        action="account_password.changed",
        changes=[
            Change(kind="account_password", id=stored_password.id, old={}, new={}),
            *await _disconnect_services(session, account.id),
        ],
    )
    # In the order of signing in, sessions before browsers: both also delete rows of others, and
    # could block each other.
    await delete_attempts(session, SIGN_IN_LIMIT, email)
    await delete_expired_sessions(session)
    await end_all_sessions(session, account.id)
    await forget_all_browsers(session, account.id)
    tokens = await replace_session(session, account.id, browser)
    await delete_attempts(session, CODES_LIMIT, email)
    await queue_job(session, send_changed_notice, account_id=account.id)
    await session.commit()
    return account, tokens


async def _disconnect_services(session: AsyncSession, account_id: UUID) -> list[Change]:
    """Whoever had taken over the account can have linked their own. The owner links theirs again
    with the new password.
    """
    removed = await session.scalars(
        delete(ExternalAccount)
        .where(ExternalAccount.account_id == account_id)
        .returning(ExternalAccount)
    )
    return [
        Change(
            kind="external_account",
            id=external.id,
            old=describe_external_account(external),
            new=None,
        )
        for external in removed
    ]


async def _count_code(session: AsyncSession, reset_id: UUID, password: str) -> tuple[str, str]:
    """Returns the address and the hash of the code.

    Counted before the code is checked, so simultaneous attempts cannot pass the limits.
    """
    reset = (
        await session.execute(
            update(PasswordReset)
            .where(
                PasswordReset.id == reset_id,
                PasswordReset.code_attempts < MAX_CODE_ATTEMPTS,
                PasswordReset.code_expires_at > func.now(),
            )
            .values(code_attempts=PasswordReset.code_attempts + 1)
            .returning(PasswordReset.email, PasswordReset.code_hash)
        )
    ).one_or_none()
    if reset is None:
        spent_for = await session.scalar(
            select(PasswordReset.email).where(PasswordReset.id == reset_id)
        )
        if spent_for is not None:
            await check_attempts_left(session, CODES_LIMIT, spent_for)
        raise CodeExpiredError
    email, code_hash = reset
    weakness = find_password_weakness(password, email=email)
    if weakness is not None:
        # Not committed, so the attempt does not count.
        raise WeakPasswordError(weakness)
    await count_attempt(session, CODES_LIMIT, email)
    await session.commit()
    return email, code_hash


async def _refuse_wrong_code(session: AsyncSession, email: str) -> NoReturn:
    """After the last attempt "try again" would be wrong, so that one is told about the block."""
    await check_attempts_left(session, CODES_LIMIT, email)
    raise WrongCodeError
