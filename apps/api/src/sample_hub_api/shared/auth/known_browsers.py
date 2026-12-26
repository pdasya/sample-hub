"""Browsers that have signed in to an account before.

Their attempts have a count of their own, so a stranger who keeps entering wrong passwords does not
block them. Being known gives no access: the password is checked as everywhere.

They write no events: like sessions, they are not data of the group.
"""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import Interval, case, delete, func, select, type_coerce, update
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.attempts import SIGN_IN_LIMIT, TooManyAttemptsError
from sample_hub_api.shared.auth.tokens import hash_token, new_token
from sample_hub_api.shared.db.accounts import Account, KnownBrowser

# Counted from the latest sign-in. Browsers keep no cookie for longer than 400 days.
KNOWN_BROWSER_LIFETIME = timedelta(days=365)

# People share the computers of a lab. The cookie has to stay small, so whoever signed in longest
# ago is dropped first.
MAX_ACCOUNTS_PER_BROWSER = 10


async def count_known_browser_attempt(
    session: AsyncSession, email: str, tokens: Sequence[str]
) -> bool:
    """Says whether the browser has signed in to this account before, and counts the attempt if so.

    Like `count_attempt`: the caller commits before the password is checked. Copies of a cookie
    share one count, because it belongs to the row and not to the sender.
    """
    if not tokens:
        return False
    is_over = KnownBrowser.attempts_reset_at <= func.now()
    counted = (
        await session.execute(
            update(KnownBrowser)
            .where(
                KnownBrowser.token_hash.in_([hash_token(token) for token in tokens]),
                KnownBrowser.expires_at > func.now(),
                KnownBrowser.account_id.in_(
                    select(Account.id).where(func.lower(Account.email) == email.lower())
                ),
            )
            .values(
                attempts=case((is_over, 1), else_=KnownBrowser.attempts + 1),
                attempts_reset_at=case(
                    (is_over, func.now() + SIGN_IN_LIMIT.window),
                    else_=func.coalesce(
                        KnownBrowser.attempts_reset_at, func.now() + SIGN_IN_LIMIT.window
                    ),
                ),
            )
            .returning(
                KnownBrowser.attempts,
                type_coerce(KnownBrowser.attempts_reset_at - func.now(), Interval),
            )
            .execution_options(synchronize_session=False)
        )
    ).all()
    for attempts, remaining in counted:
        if attempts > SIGN_IN_LIMIT.max_attempts:
            # Not committed, so attempts during the block neither count nor prolong it.
            raise TooManyAttemptsError(SIGN_IN_LIMIT, remaining)
    return bool(counted)


async def remember_browser(
    session: AsyncSession, account_id: UUID, tokens: Sequence[str]
) -> tuple[str, ...]:
    """Call it after a successful sign-in. Returns all tokens that the browser keeps from now on.

    The token of this account is replaced, so an older copy of the cookie is no longer known. The
    new one starts without attempts.
    """
    hashes = [hash_token(token) for token in tokens]
    await session.execute(delete(KnownBrowser).where(KnownBrowser.expires_at <= func.now()))
    await session.execute(
        delete(KnownBrowser).where(
            KnownBrowser.account_id == account_id, KnownBrowser.token_hash.in_(hashes)
        )
    )
    of_others = set(
        await session.scalars(
            select(KnownBrowser.token_hash).where(KnownBrowser.token_hash.in_(hashes))
        )
    )
    token = new_token()
    session.add(
        KnownBrowser(
            account_id=account_id,
            token_hash=hash_token(token),
            expires_at=func.now() + KNOWN_BROWSER_LIFETIME,
        )
    )
    await session.flush()
    known = (token, *(token for token in tokens if hash_token(token) in of_others))
    # A copy of the cookie does not keep what the browser itself has lost.
    dropped = [hash_token(token) for token in known[MAX_ACCOUNTS_PER_BROWSER:]]
    if dropped:
        await session.execute(delete(KnownBrowser).where(KnownBrowser.token_hash.in_(dropped)))
    return known[:MAX_ACCOUNTS_PER_BROWSER]


async def forget_all_browsers(session: AsyncSession, account_id: UUID) -> None:
    """For a new password. Whoever knew the old one could have made any number of browsers known,
    and each has a count of its own.
    """
    await session.execute(delete(KnownBrowser).where(KnownBrowser.account_id == account_id))
