"""Shared workspaces, their members and the roles."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Row, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.invitations import revoke_invitations_of
from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.access.series import remove_series_roles_of
from sample_hub_api.shared.access.workspaces import lock_members
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.step_templates import describe_copied_templates


class PersonalWorkspaceError(Exception):
    """A personal workspace has no name that could be changed."""


class MemberNotFoundError(Exception):
    pass


class NotAllowedError(Exception):
    """The right to manage the members was lost after the request was checked."""


class EditConflictError(Exception):
    """Someone else changed it after it was loaded."""


class LastOwnerError(Exception):
    """The workspace would be left without an owner."""


async def create_workspace(session: AsyncSession, owner_id: UUID, name: str) -> Workspace:
    """Creates a shared workspace with this person as its owner and only member."""
    workspace = Workspace(name=name)
    session.add(workspace)
    await session.flush()
    owner = WorkspaceMember(workspace_id=workspace.id, account_id=owner_id, role=Role.OWNER)
    session.add(owner)
    await session.flush()
    record_event(
        session,
        actor_id=owner_id,
        action="workspace.created",
        changes=[
            Change(kind="workspace", id=workspace.id, old=None, new={"name": name}),
            Change(
                kind="workspace_member",
                id=owner.id,
                old=None,
                new={"workspace_id": workspace.id, "account_id": owner_id, "role": owner.role},
            ),
            *await describe_copied_templates(session, workspace.id),
        ],
    )
    await session.commit()
    return workspace


async def rename_workspace(
    session: AsyncSession, actor_id: UUID, workspace: Workspace, name: str, version: int
) -> None:
    if workspace.is_personal:
        raise PersonalWorkspaceError
    # Read again under a lock: a change made since the access check counts too.
    await session.refresh(workspace, with_for_update=True)
    if workspace.version != version:
        raise EditConflictError
    if workspace.name == name:
        return
    change = Change(
        kind="workspace", id=workspace.id, old={"name": workspace.name}, new={"name": name}
    )
    workspace.name = name
    record_event(session, actor_id=actor_id, action="workspace.renamed", changes=[change])
    await session.commit()


async def list_members(
    session: AsyncSession, workspace_id: UUID
) -> Sequence[Row[UUID, str, str, str, int]]:
    query = (
        select(
            WorkspaceMember.account_id,
            Account.name,
            Account.email,
            WorkspaceMember.role,
            WorkspaceMember.version,
        )
        .join(Account, Account.id == WorkspaceMember.account_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.id)
    )
    return (await session.execute(query)).all()


async def change_role(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    account_id: UUID,
    role: Role,
    version: int,
) -> None:
    member = await _lock_member(session, actor_id, workspace_id, account_id, new_role=role)
    if member.version != version:
        raise EditConflictError
    if member.role == role:
        return
    # A removed member has no row any more, so the event itself says who it was and where.
    who = {"workspace_id": workspace_id, "account_id": account_id}
    old = {**who, "role": member.role}
    member.role = role
    revoked = (
        []
        if may(role, Action.MANAGE)
        else await revoke_invitations_of(session, workspace_id, account_id)
    )
    record_event(
        session,
        actor_id=actor_id,
        action="workspace_member.role_changed",
        changes=[
            Change(kind="workspace_member", id=member.id, old=old, new={**who, "role": role}),
            *revoked,
        ],
    )
    await session.commit()


async def remove_member(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, account_id: UUID
) -> None:
    member = await _lock_member(session, actor_id, workspace_id, account_id, new_role=None)
    old = {"workspace_id": workspace_id, "account_id": account_id, "role": member.role}
    series_roles = await remove_series_roles_of(session, workspace_id, account_id)
    await session.delete(member)
    record_event(
        session,
        actor_id=actor_id,
        action="workspace_member.removed",
        changes=[
            Change(kind="workspace_member", id=member.id, old=old, new=None),
            *series_roles,
            *await revoke_invitations_of(session, workspace_id, account_id),
        ],
    )
    await session.commit()


async def _lock_member(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    account_id: UUID,
    *,
    new_role: Role | None,
) -> WorkspaceMember:
    """Returns the member if they may get the new role, or be removed if it is None.

    Locks all members, so that two owners who remove each other at the same time wait for one
    another, and the second one is checked against what the first one left.
    """
    members = await lock_members(session, workspace_id)
    member = members.get(account_id)
    if member is None:
        raise MemberNotFoundError
    actor = members.get(actor_id)
    if actor is None or not may(Role(actor.role), Action.MANAGE):
        raise NotAllowedError
    owners = [other for other in members.values() if other.role == Role.OWNER]
    if owners == [member] and new_role != Role.OWNER:
        raise LastOwnerError
    return member
