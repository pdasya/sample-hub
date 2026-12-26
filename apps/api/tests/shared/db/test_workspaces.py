import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import make_account, make_personal_workspace


async def test_account_has_one_personal_workspace(session: AsyncSession) -> None:
    account = await make_account(session)
    await make_personal_workspace(session, account)

    with pytest.raises(IntegrityError, match="workspaces_personal_account_id_key"):
        await make_personal_workspace(session, account)


async def test_account_with_a_workspace_cannot_be_deleted(session: AsyncSession) -> None:
    account = await make_account(session)
    await make_personal_workspace(session, account)

    await session.delete(account)
    with pytest.raises(IntegrityError, match="workspaces_personal_account_id_fkey"):
        await session.flush()


@pytest.mark.parametrize(
    "statement", ["DELETE FROM workspaces", "UPDATE workspaces SET personal_account_id = NULL"]
)
async def test_api_cannot_take_a_workspace_from_its_owner(
    session: AsyncSession, statement: str
) -> None:
    await make_personal_workspace(session, await make_account(session))

    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
