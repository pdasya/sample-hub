"""Each test gets a clean database, also after a commit."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.parametrize("run", [1, 2])
async def test_committed_changes_do_not_reach_the_next_test(
    session: AsyncSession, run: int
) -> None:
    left_over = await session.scalar(text("SELECT to_regclass('invented_samples')::text"))
    assert left_over is None

    await session.execute(text("CREATE TABLE invented_samples (label text)"))
    await session.execute(text("INSERT INTO invented_samples VALUES ('INVENTED-01')"))
    await session.commit()
    await session.rollback()

    assert await session.scalar(text("SELECT count(*) FROM invented_samples")) == 1
