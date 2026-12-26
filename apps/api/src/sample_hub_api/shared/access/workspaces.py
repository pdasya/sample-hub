"""Access to workspaces.

A personal workspace is open to its owner and to nobody else, whatever else is stored about it.
"""

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.workspaces import Workspace


def open_workspace_ids(account_id: UUID) -> Select[UUID]:
    """For every query that is not about one workspace: `workspace_id.in_(open_workspace_ids(…))`.

    A subquery and not a condition, because a condition on `workspaces` in a query for another
    table would silently let every row through if the join was forgotten.
    """
    return select(Workspace.id).where(Workspace.personal_account_id == account_id)


async def find_workspace(
    session: AsyncSession, account_id: UUID, workspace_id: UUID
) -> Workspace | None:
    """None also if it exists but this person may not open it."""
    workspace: Workspace | None = await session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id, Workspace.id.in_(open_workspace_ids(account_id))
        )
    )
    return workspace
