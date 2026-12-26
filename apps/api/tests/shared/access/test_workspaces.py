from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.access.workspaces import open_workspace_ids
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    make_account,
    make_member,
    make_personal_workspace,
    make_shared_workspace,
)


async def test_filter_works_for_two_people_in_one_statement(session: AsyncSession) -> None:
    person, other = await make_account(session), await make_account(session)
    await make_personal_workspace(session, person)
    of_other = await make_personal_workspace(session, other)
    await make_member(session, of_other, person, Role.OWNER)
    await make_shared_workspace(session, {other: Role.OWNER})
    common = await make_shared_workspace(session, {other: Role.OWNER, person: Role.VIEWER})

    found = await session.scalars(
        select(Workspace.id).where(
            Workspace.id.in_(open_workspace_ids(person.id)),
            Workspace.id.in_(open_workspace_ids(other.id)),
        )
    )

    assert found.all() == [common.id]
