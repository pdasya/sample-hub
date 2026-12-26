"""Sessions of signed-in browsers. The caller commits."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.known_browsers import remember_browser
from sample_hub_api.shared.auth.tokens import (
    BrowserTokens,
    SignedInTokens,
    hash_token,
    new_token,
)
from sample_hub_api.shared.db.accounts import Account, AccountSession

# Counted from signing in, however often the session is used.
SESSION_LIFETIME = timedelta(days=30)


async def start_session(session: AsyncSession, account_id: UUID) -> str:
    """Returns the token for the browser. It is not stored and cannot be read again."""
    token = new_token()
    session.add(
        AccountSession(
            account_id=account_id,
            token_hash=hash_token(token),
            expires_at=func.now() + SESSION_LIFETIME,
        )
    )
    await session.flush()
    return token


async def replace_session(
    session: AsyncSession, account_id: UUID, browser: BrowserTokens
) -> SignedInTokens:
    """Signs this browser in, whoever was signed in before, and remembers it for the account."""
    await delete_expired_sessions(session)
    if browser.session:
        await end_session(session, browser.session)
    session_token = await start_session(session, account_id)
    known = await remember_browser(session, account_id, browser.known)
    return SignedInTokens(session=session_token, known=known)


async def find_signed_in_account(session: AsyncSession, token: str) -> Account | None:
    account: Account | None = await session.scalar(
        select(Account)
        .join(AccountSession, AccountSession.account_id == Account.id)
        .where(
            AccountSession.token_hash == hash_token(token),
            AccountSession.expires_at > func.now(),
        )
    )
    return account


async def end_session(session: AsyncSession, token: str) -> None:
    await session.execute(
        delete(AccountSession).where(AccountSession.token_hash == hash_token(token))
    )


async def end_all_sessions(session: AsyncSession, account_id: UUID) -> None:
    await session.execute(delete(AccountSession).where(AccountSession.account_id == account_id))


async def delete_expired_sessions(session: AsyncSession) -> None:
    await session.execute(delete(AccountSession).where(AccountSession.expires_at <= func.now()))
