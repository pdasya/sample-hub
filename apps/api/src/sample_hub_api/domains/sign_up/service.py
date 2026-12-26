"""Signing up.

An address that already has an account goes through the same steps, with the same answers and the
same work. Only the email differs, and only the owner of the mailbox reads it.

Sign-ups write no events: an event can never be deleted, and the address may belong to a stranger.
The first event is the one of the created account.
"""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.sign_up.emails import account_exists_email, code_email
from sample_hub_api.shared.auth.accounts import create_account, find_sign_in_ways
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT, count_email, delete_attempts
from sample_hub_api.shared.auth.codes import (
    CODE_LIFETIME,
    CODE_LIFETIME_MINUTES,
    MAX_CODE_ATTEMPTS,
    CodeExpiredError,
    WrongCodeError,
    new_code,
)
from sample_hub_api.shared.auth.passwords import check_password, hash_in_thread
from sample_hub_api.shared.auth.sessions import replace_session
from sample_hub_api.shared.auth.tokens import BrowserTokens, SignedInTokens
from sample_hub_api.shared.db.accounts import Account, AccountPassword, SignUp
from sample_hub_api.shared.email.content import Email

# So long a new code can be requested without filling in the form again.
SIGN_UP_LIFETIME = timedelta(days=1)


class SignUpNotFoundError(Exception):
    pass


async def start_sign_up(
    session: AsyncSession, name: str, email: str, password: str
) -> tuple[UUID, Email]:
    """Returns the id of the sign-up and the email to send."""
    await count_email(session, email)
    await session.commit()
    code = new_code()
    password_hash = await hash_in_thread(password)
    code_hash = await hash_in_thread(code)

    # A code renewed at the last moment still works for its whole time.
    await session.execute(
        delete(SignUp).where(
            SignUp.created_at <= func.now() - SIGN_UP_LIFETIME,
            SignUp.code_expires_at <= func.now(),
        )
    )
    await delete_attempts(session, EMAIL_LIMIT)
    sign_up = SignUp(
        name=name,
        email=email,
        password_hash=password_hash,
        code_hash=code_hash,
        code_expires_at=func.now() + CODE_LIFETIME,
    )
    session.add(sign_up)
    message = await _choose_email(session, email, code)
    await session.commit()
    return sign_up.id, message


async def renew_code(session: AsyncSession, sign_up_id: UUID) -> Email:
    """Returns the email with a new code. The old code stops working."""
    email = await session.scalar(
        select(SignUp.email).where(
            SignUp.id == sign_up_id, SignUp.created_at > func.now() - SIGN_UP_LIFETIME
        )
    )
    if email is None:
        raise SignUpNotFoundError
    await count_email(session, email)
    await session.commit()
    code = new_code()
    code_hash = await hash_in_thread(code)

    # It can have been confirmed in the meantime.
    renewed_id = await session.scalar(
        update(SignUp)
        .where(SignUp.id == sign_up_id)
        .values(code_hash=code_hash, code_attempts=0, code_expires_at=func.now() + CODE_LIFETIME)
        .returning(SignUp.id)
    )
    if renewed_id is None:
        raise SignUpNotFoundError
    message = await _choose_email(session, email, code)
    await session.commit()
    return message


async def confirm_sign_up(
    session: AsyncSession, sign_up_id: UUID, code: str, browser: BrowserTokens
) -> tuple[Account, SignedInTokens]:
    """Creates the account and signs in to it. The new session replaces the previous one."""
    # Counted before the code is checked, so simultaneous attempts cannot pass the limit.
    code_hash = await session.scalar(
        update(SignUp)
        .where(
            SignUp.id == sign_up_id,
            SignUp.code_attempts < MAX_CODE_ATTEMPTS,
            SignUp.code_expires_at > func.now(),
        )
        .values(code_attempts=SignUp.code_attempts + 1)
        .returning(SignUp.code_hash)
    )
    await session.commit()
    if code_hash is None:
        raise CodeExpiredError
    if not await check_password(code, code_hash):
        raise WrongCodeError

    # The code can have been used or replaced while it was checked.
    sign_up = await session.scalar(
        delete(SignUp)
        .where(SignUp.id == sign_up_id, SignUp.code_hash == code_hash)
        .returning(SignUp)
    )
    if sign_up is None:
        raise CodeExpiredError
    account = await create_account(
        session,
        name=sign_up.name,
        email=sign_up.email,
        way=AccountPassword(password_hash=sign_up.password_hash),
    )
    if account is None:
        # The address has an account: the code was guessed, or sent before the account existed. Not
        # committed, so the sign-up stays and the answers go on as for any wrong code.
        raise WrongCodeError
    tokens = await replace_session(session, account.id, browser)
    await session.commit()
    return account, tokens


async def _choose_email(session: AsyncSession, email: str, code: str) -> Email:
    ways = await find_sign_in_ways(session, email)
    if ways:
        return account_exists_email(email, ways.as_text())
    return code_email(email, code, valid_minutes=CODE_LIFETIME_MINUTES)
