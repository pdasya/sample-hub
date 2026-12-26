"""Signing up.

An address that already has an account goes through the same steps, with the same answers and the
same work. Only the email differs, and only the owner of the mailbox reads it.

Sign-ups write no events: an event can never be deleted, and the address may belong to a stranger.
The first event is the one of the created account.
"""

import secrets
from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.sign_up.emails import account_exists_email, code_email
from sample_hub_api.shared.auth.attempts import Limit, count_attempt, delete_attempts
from sample_hub_api.shared.auth.passwords import check_password, hash_in_thread
from sample_hub_api.shared.auth.sessions import end_session, start_session
from sample_hub_api.shared.db.accounts import Account, AccountPassword, EmailAttempts, SignUp
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.email.mailer import Email
from sample_hub_api.shared.events import Change, record_event

CODE_LIFETIME = timedelta(minutes=15)
MAX_CODE_ATTEMPTS = 5
MAX_EMAILS = 5
EMAILS_WINDOW = timedelta(hours=1)
# So long a new code can be requested without filling in the form again.
SIGN_UP_LIFETIME = timedelta(days=1)

_EMAIL_LIMIT = Limit(EmailAttempts, MAX_EMAILS, EMAILS_WINDOW)


class SignUpNotFoundError(Exception):
    pass


class WrongCodeError(Exception):
    pass


class CodeExpiredError(Exception):
    """Too old, used, or entered wrongly too often."""


async def start_sign_up(
    session: AsyncSession, name: str, email: str, password: str
) -> tuple[UUID, Email]:
    """Returns the id of the sign-up and the email to send."""
    await _count_email(session, email)
    code = _new_code()
    password_hash = await hash_in_thread(password)
    code_hash = await hash_in_thread(code)

    # A code renewed at the last moment still works for its whole time.
    await session.execute(
        delete(SignUp).where(
            SignUp.created_at <= func.now() - SIGN_UP_LIFETIME,
            SignUp.code_expires_at <= func.now(),
        )
    )
    await delete_attempts(session, _EMAIL_LIMIT)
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
    await _count_email(session, email)
    code = _new_code()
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
    session: AsyncSession, sign_up_id: UUID, code: str, *, previous_token: str | None
) -> tuple[Account, str]:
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
    account = await _create_account(session, sign_up)
    if account is None:
        # The address has an account: the code was guessed, or sent before the account existed. Not
        # committed, so the sign-up stays and the answers go on as for any wrong code.
        raise WrongCodeError
    if previous_token:
        await end_session(session, previous_token)
    token = await start_session(session, account.id)
    await session.commit()
    return account, token


async def _create_account(session: AsyncSession, sign_up: SignUp) -> Account | None:
    """Creates it with its personal workspace. None if the address already has an account."""
    account: Account | None = await session.scalar(
        insert(Account)
        .values(name=sign_up.name, email=sign_up.email)
        .on_conflict_do_nothing()
        .returning(Account)
    )
    if account is None:
        return None
    password = AccountPassword(account_id=account.id, password_hash=sign_up.password_hash)
    workspace = Workspace(personal_account_id=account.id)
    session.add_all([password, workspace])
    await session.flush()
    record_event(
        session,
        actor_id=account.id,
        action="account.created",
        changes=[
            Change(
                kind="account",
                id=account.id,
                old=None,
                new={"name": account.name, "email": account.email},
            ),
            Change(kind="account_password", id=password.id, old={}, new={}),
            Change(
                kind="workspace",
                id=workspace.id,
                old=None,
                new={"personal_account_id": account.id},
            ),
        ],
    )
    return account


async def _choose_email(session: AsyncSession, email: str, code: str) -> Email:
    has_account = await session.scalar(
        select(Account.id).where(func.lower(Account.email) == email.lower())
    )
    if has_account:
        return account_exists_email(email)
    return code_email(email, code, valid_minutes=int(CODE_LIFETIME.total_seconds() // 60))


async def _count_email(session: AsyncSession, email: str) -> None:
    # Many providers deliver "a.b+x@" and "ab@" to one mailbox. Where they are two mailboxes, these
    # only share the count.
    local, _, domain = email.partition("@")
    mailbox = f"{local.partition('+')[0].replace('.', '')}@{domain}"
    await count_attempt(session, _EMAIL_LIMIT, mailbox)
    await session.commit()


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06}"
