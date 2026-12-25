"""Each test gets a clean database, also after a commit."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account
from tests.factories import make_account


@pytest.mark.parametrize("run", [1, 2])
async def test_committed_changes_do_not_reach_the_next_test(
    session: AsyncSession, run: int
) -> None:
    count = select(func.count()).select_from(Account)
    assert await session.scalar(count) == 0

    await make_account(session)
    await session.commit()
    await session.rollback()

    assert await session.scalar(count) == 1
