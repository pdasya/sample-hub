"""Checking an email address and a password, with a limit on attempts."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT, count_attempt, delete_attempts
from sample_hub_api.shared.auth.known_browsers import count_known_browser_attempt
from sample_hub_api.shared.auth.passwords import check_password
from sample_hub_api.shared.db.accounts import Account, AccountPassword


class WrongCredentialsError(Exception):
    """Says neither whether the address has an account nor whether that account has a password."""


async def check_credentials(
    session: AsyncSession, email: str, password: str, *, known_tokens: Sequence[str]
) -> Account:
    """Commits the attempt before the check.

    A browser that has signed in to the account before has a count of its own.

    Afterwards the password cannot change until the caller commits, so a session that is started
    before that is ended by the change.
    """
    is_known = await count_known_browser_attempt(session, email, known_tokens)
    if not is_known:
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
    # wait, so that it also ends a session that starts here.
    current_id = await session.scalar(
        select(AccountPassword.id)
        .where(
            AccountPassword.account_id == account.id, AccountPassword.password_hash == password_hash
        )
        .with_for_update(read=True)
    )
    if current_id is None:
        raise WrongCredentialsError

    # The attempts of strangers go on counting when a known browser signs in.
    await delete_attempts(session, SIGN_IN_LIMIT, None if is_known else email)
    return account
