import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import (
    make_account,
    make_member,
    make_personal_workspace,
    make_shared_workspace,
)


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


async def test_person_has_one_role_in_a_workspace(session: AsyncSession) -> None:
    account = await make_account(session)
    workspace = await make_shared_workspace(session, {account: Role.OWNER})

    with pytest.raises(IntegrityError, match="workspace_members_workspace_id_account_id_key"):
        await make_member(session, workspace, account, Role.VIEWER)


@pytest.mark.parametrize("role", [*Role, "admin"])
async def test_database_knows_the_same_roles_as_the_code(session: AsyncSession, role: str) -> None:
    account = await make_account(session)
    workspace = await make_shared_workspace(session, {})
    session.add(WorkspaceMember(workspace_id=workspace.id, account_id=account.id, role=role))

    if role in list(Role):
        await session.flush()
        return
    with pytest.raises(IntegrityError, match="workspace_members_role_check"):
        await session.flush()


async def test_account_of_a_member_cannot_be_deleted(session: AsyncSession) -> None:
    account = await make_account(session)
    await make_shared_workspace(session, {account: Role.OWNER})

    await session.delete(account)
    with pytest.raises(IntegrityError, match="workspace_members_account_id_fkey"):
        await session.flush()


@pytest.mark.parametrize("column", ["workspace_id", "account_id"])
async def test_api_cannot_move_a_member(session: AsyncSession, column: str) -> None:
    await make_shared_workspace(session, {await make_account(session): Role.OWNER})

    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(f"UPDATE workspace_members SET {column} = {column}"))


async def test_only_a_shared_workspace_has_a_name(session: AsyncSession) -> None:
    account = await make_account(session)

    for workspace in (Workspace(), Workspace(personal_account_id=account.id, name="Invented")):
        with pytest.raises(IntegrityError, match="workspaces_shared_name_check"):
            async with session.begin_nested():
                session.add(workspace)


@pytest.mark.parametrize("name", ["", " Invented", "Invented\nGroup", "a" * 201])
async def test_database_refuses_a_wrong_name(session: AsyncSession, name: str) -> None:
    session.add(Workspace(name=name))
    with pytest.raises(IntegrityError, match="workspaces_name_check"):
        await session.flush()
