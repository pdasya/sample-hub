import asyncio
from collections import Counter

from sqlalchemy import URL, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.invitations import service
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.workspaces import Invitation, WorkspaceMember
from tests.factories import make_account, make_invitation, make_shared_workspace


async def test_simultaneous_answers_and_a_revocation_have_one_outcome(
    owner_url: URL, database_url: URL
) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)

    # Each has its own connection, so the rows are committed, and only the owner can delete them.
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            owner, person = await make_account(session), await make_account(session)
            workspace = await make_shared_workspace(session, {owner: Role.OWNER})
            invitation = await make_invitation(session, workspace, owner, email=person.email)
            await session.commit()

        async def end(action: str) -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                try:
                    if action == "accept":
                        await service.accept(session, person, invitation.id)
                    elif action == "decline":
                        await service.decline(session, person, invitation.id)
                    else:
                        await service.revoke(session, owner.id, workspace.id, invitation.id)
                except (service.InvitationEndedError, service.InvitationNotFoundError):
                    return "refused"
            return action

        results = Counter(
            await asyncio.gather(*(end(a) for a in ("accept", "decline", "revoke") * 3))
        )
        async with AsyncSession(engine) as session:
            outcome = await session.scalar(select(Invitation.outcome))
            members = await session.scalar(select(func.count()).select_from(WorkspaceMember))
    finally:
        owner_engine = create_async_engine(owner_url, poolclass=NullPool)
        async with owner_engine.begin() as connection:
            # Not TRUNCATE ... CASCADE: it would also empty step_types, built-in types included.
            for table in ("events", "invitations", "workspace_members", "workspaces", "accounts"):
                await connection.execute(text(f"DELETE FROM {table}"))
        await owner_engine.dispose()
        await engine.dispose()

    (winner,) = results.keys() - {"refused"}
    assert results == {winner: 1, "refused": 8}
    assert outcome == {"accept": "accepted", "decline": "declined", "revoke": "revoked"}[winner]
    assert members == (2 if winner == "accept" else 1)
