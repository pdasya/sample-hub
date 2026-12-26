"""Signing in and out.

Neither sessions nor known browsers nor attempts write events: they are not data of the group.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.credentials import check_credentials
from sample_hub_api.shared.auth.sessions import end_session, replace_session
from sample_hub_api.shared.auth.tokens import BrowserTokens, SignedInTokens
from sample_hub_api.shared.db.accounts import Account


async def sign_in(
    session: AsyncSession, email: str, password: str, browser: BrowserTokens
) -> tuple[Account, SignedInTokens]:
    """Returns the account and the new tokens of the browser. Its previous session ends."""
    account = await check_credentials(session, email, password, known_tokens=browser.known)
    tokens = await replace_session(session, account.id, browser)
    await session.commit()
    return account, tokens


async def sign_out(session: AsyncSession, token: str) -> None:
    await end_session(session, token)
    await session.commit()
