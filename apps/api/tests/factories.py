"""Rows for tests. The values are invented."""

from itertools import count
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.passwords import hash_password
from sample_hub_api.shared.db.accounts import Account, AccountPassword

PASSWORD = "invented-password"

_numbers = count(1)


async def make_account(session: AsyncSession, **values: Any) -> Account:
    number = next(_numbers)
    defaults = {"name": f"Invented Person {number}", "email": f"person-{number}@example.com"}
    account = Account(**{**defaults, **values})
    session.add(account)
    await session.flush()
    return account


async def make_account_with_password(session: AsyncSession, **values: Any) -> Account:
    """Signs in with PASSWORD. Committed, so that a rollback in a service keeps it."""
    account = await make_account(session, **values)
    session.add(AccountPassword(account_id=account.id, password_hash=hash_password(PASSWORD)))
    await session.commit()
    return account
