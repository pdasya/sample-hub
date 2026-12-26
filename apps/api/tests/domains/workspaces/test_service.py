import asyncio

from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.workspaces import service
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import make_account, make_shared_workspace


async def test_two_owners_cannot_remove_each_other_at_the_same_time(
    database_url: URL, owner_url: URL
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    owner_engine = create_async_engine(owner_url, poolclass=NullPool, hide_parameters=True)

    async def remove(actor: Account, other: Account) -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await service.remove_member(session, actor.id, workspace.id, other.id)
            except (service.NotAllowedError, service.MemberNotFoundError) as error:
                return type(error).__name__
        return "removed"

    # Each owner has their own connection, so the rows are committed and removed here.
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            first, second = await make_account(session), await make_account(session)
            workspace = await make_shared_workspace(
                session, {first: Role.OWNER, second: Role.OWNER}
            )
            await session.commit()
        results = await asyncio.gather(remove(first, second), remove(second, first))
        async with AsyncSession(engine) as session:
            roles = (await session.scalars(select(WorkspaceMember.role))).all()
    finally:
        # The API may delete neither events nor workspaces.
        async with AsyncSession(owner_engine) as session:
            for table in (Event, WorkspaceMember, Workspace, Account):
                await session.execute(delete(table))
            await session.commit()
        await engine.dispose()
        await owner_engine.dispose()

    assert sorted(results) == ["NotAllowedError", "removed"]
    assert roles == ["owner"]
