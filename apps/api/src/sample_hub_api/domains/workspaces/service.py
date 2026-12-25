"""Reading workspaces."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.workspaces import open_workspace_ids
from sample_hub_api.shared.db.workspaces import Workspace


async def list_workspaces(session: AsyncSession, account_id: UUID) -> Sequence[Workspace]:
    return (
        await session.scalars(
            select(Workspace)
            .where(Workspace.id.in_(open_workspace_ids(account_id)))
            .order_by(Workspace.id)
        )
    ).all()
