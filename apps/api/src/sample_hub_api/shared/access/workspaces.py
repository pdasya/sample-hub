"""Access to workspaces.

A personal workspace is open to its owner and to nobody else, whatever else is stored about it. A
shared one is open to its members, each with a role.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, Subquery, literal, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember


@dataclass(frozen=True, slots=True)
class WorkspaceAccess:
    """A workspace that a person may open, and their role in it."""

    workspace: Workspace
    role: Role


def workspace_roles() -> Subquery:
    """One row for each workspace and each person who may open it. Filter it by one of the two."""
    personal = select(
        Workspace.id.label("workspace_id"),
        Workspace.personal_account_id.label("account_id"),
        literal(Role.OWNER.value).label("role"),
    )
    shared = select(
        WorkspaceMember.workspace_id, WorkspaceMember.account_id, WorkspaceMember.role
    ).join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
    return union_all(
        personal.where(Workspace.personal_account_id.is_not(None)),
        # A member row of a personal workspace must open it to nobody.
        shared.where(Workspace.personal_account_id.is_(None)),
    ).subquery()


def open_workspace_ids(account_id: UUID) -> Select[UUID]:
    """For every query that is not about one workspace: `workspace_id.in_(open_workspace_ids(…))`.

    Only for reading: it also returns workspaces where the person is a Viewer. For anything that
    belongs to a series, use `open_series_ids()` of `shared/access/series.py`: a series can be
    closed to a part of its workspace.

    A subquery and not a condition, because a condition on `workspaces` in a query for another
    table would silently let every row through if the join was forgotten.
    """
    roles = workspace_roles()
    return select(roles.c.workspace_id).where(roles.c.account_id == account_id)


def _open_workspaces(account_id: UUID) -> Select[Workspace, str]:
    roles = workspace_roles()
    return (
        select(Workspace, roles.c.role)
        .join(roles, roles.c.workspace_id == Workspace.id)
        .where(roles.c.account_id == account_id)
    )


async def list_open_workspaces(
    session: AsyncSession, account_id: UUID
) -> Sequence[WorkspaceAccess]:
    rows = await session.execute(_open_workspaces(account_id).order_by(Workspace.id))
    return [WorkspaceAccess(workspace, Role(role)) for workspace, role in rows]


async def find_workspace(
    session: AsyncSession, account_id: UUID, workspace_id: UUID
) -> WorkspaceAccess | None:
    """None also if it exists but this person may not open it."""
    query = _open_workspaces(account_id).where(Workspace.id == workspace_id)
    row = (await session.execute(query)).one_or_none()
    return WorkspaceAccess(row[0], Role(row[1])) if row else None


async def lock_workspace(session: AsyncSession, workspace_id: UUID) -> None:
    await session.execute(
        select(Workspace.id).where(Workspace.id == workspace_id).with_for_update(key_share=True)
    )


async def lock_members(session: AsyncSession, workspace_id: UUID) -> dict[UUID, WorkspaceMember]:
    """The members of a shared workspace by account, locked with it until the transaction ends.

    For everything that depends on who the owners are at this moment.
    """
    await lock_workspace(session, workspace_id)
    query = (
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.id)
        .with_for_update()
    )
    return {member.account_id: member for member in await session.scalars(query)}
