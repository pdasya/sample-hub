"""Access to workspaces.

A personal workspace is open to its owner and to nobody else, whatever else is stored about it.
"""

from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.workspaces import Workspace


def is_open_to(account_id: UUID) -> ColumnElement[bool]:
    """The condition of every query for workspaces."""
    return Workspace.personal_account_id == account_id


async def find_workspace(
    session: AsyncSession, account_id: UUID, workspace_id: UUID
) -> Workspace | None:
    """None also if it exists but this person may not open it."""
    workspace: Workspace | None = await session.scalar(
        select(Workspace).where(Workspace.id == workspace_id, is_open_to(account_id))
    )
    return workspace
