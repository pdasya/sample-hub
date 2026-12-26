"""Signing in and out.

Neither sessions nor attempts write events: they are not data of the group.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.credentials import check_credentials
from sample_hub_api.shared.auth.sessions import end_session, replace_session
from sample_hub_api.shared.db.accounts import Account


async def sign_in(
    session: AsyncSession, email: str, password: str, *, previous_token: str | None
) -> tuple[Account, str]:
    """Returns the account and the token of a new session, which replaces the previous one."""
    account = await check_credentials(session, email, password)
    token = await replace_session(session, account.id, previous_token=previous_token)
    await session.commit()
    return account, token


async def sign_out(session: AsyncSession, token: str) -> None:
    await end_session(session, token)
    await session.commit()
