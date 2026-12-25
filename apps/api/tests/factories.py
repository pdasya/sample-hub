"""Rows for tests. The values are invented."""

from itertools import count
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account

_numbers = count(1)


async def make_account(session: AsyncSession, **values: Any) -> Account:
    number = next(_numbers)
    defaults = {"name": f"Invented Person {number}", "email": f"person-{number}@example.com"}
    account = Account(**{**defaults, **values})
    session.add(account)
    await session.flush()
    return account
