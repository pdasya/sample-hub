"""Who may see and change a series. What the roles mean is in `shared/access/series.py`."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Row, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.series.service import EditConflictError, lock_series
from sample_hub_api.shared.access.roles import Action, Role
from sample_hub_api.shared.access.series import member_state, series_roles
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.samples import GroupAccess, SeriesMember
from sample_hub_api.shared.db.workspaces import WorkspaceMember
from sample_hub_api.shared.events import Change, record_event


class MemberNotFoundError(Exception):
    """The person does not belong to the workspace, or has no role of their own to remove."""


class OwnerRoleError(Exception):
    """The owner of a series cannot get another role in it."""


async def list_members(
    session: AsyncSession, series_id: UUID
) -> Sequence[Row[UUID, str, str, str | None, str | None, str | None]]:
    """Everyone in the workspace, also those to whom the series is closed."""
    roles = series_roles()
    query = (
        select(
            roles.c.account_id,
            Account.name,
            Account.email,
            roles.c.role,
            roles.c.direct_role,
            roles.c.group_role,
        )
        .join(Account, Account.id == roles.c.account_id)
        .where(roles.c.series_id == series_id)
        .order_by(Account.name, Account.id)
    )
    return (await session.execute(query)).all()


async def change_group_access(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    *,
    group_access: GroupAccess,
    version: int,
) -> None:
    series = await lock_series(
        session, actor_id, workspace_id, series_id, version, action=Action.MANAGE
    )
    if series.group_access == group_access:
        return
    change = Change(
        kind="series",
        id=series.id,
        old={"group_access": series.group_access},
        new={"group_access": group_access},
    )
    series.group_access = group_access
    record_event(session, actor_id=actor_id, action="series.access_changed", changes=[change])
    await session.commit()


async def set_role(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    series_id: UUID,
    account_id: UUID,
    *,
    role: Role,
    previous_role: Role | None,
) -> None:
    """Gives a role, or changes the one that the person has. `previous_role` is the one
    that was shown to the actor.
    """
    series = await lock_series(
        session, actor_id, workspace_id, series_id, None, action=Action.MANAGE
    )
    if series.owner_id == account_id:
        raise OwnerRoleError
    # Locked, so that nobody removes the person from the workspace at this moment.
    in_workspace = await session.scalar(
        select(WorkspaceMember.id)
        .where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.account_id == account_id
        )
        .with_for_update(read=True, key_share=True)
    )
    if in_workspace is None:
        raise MemberNotFoundError
    member = await _find_member(session, series_id, account_id)
    if previous_role != (member.role if member else None):
        raise EditConflictError
    if member is None:
        member = SeriesMember(
            series_id=series_id, workspace_id=workspace_id, account_id=account_id, role=role
        )
        session.add(member)
        await session.flush()
        old, action = None, "series_member.added"
    elif member.role == role:
        return
    else:
        old, action = member_state(member), "series_member.role_changed"
        member.role = role
    change = Change(kind="series_member", id=member.id, old=old, new=member_state(member))
    record_event(session, actor_id=actor_id, action=action, changes=[change])
    await session.commit()


async def remove_role(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, series_id: UUID, account_id: UUID
) -> None:
    """The person keeps what the series allows to the whole group."""
    await lock_series(session, actor_id, workspace_id, series_id, None, action=Action.MANAGE)
    member = await _find_member(session, series_id, account_id)
    if member is None:
        raise MemberNotFoundError
    await session.delete(member)
    change = Change(kind="series_member", id=member.id, old=member_state(member), new=None)
    record_event(session, actor_id=actor_id, action="series_member.removed", changes=[change])
    await session.commit()


async def _find_member(
    session: AsyncSession, series_id: UUID, account_id: UUID
) -> SeriesMember | None:
    """Call it after `lock_series()`. Removing the person from the workspace does not take that
    lock, so the row is locked as well.
    """
    found: SeriesMember | None = await session.scalar(
        select(SeriesMember)
        .where(SeriesMember.series_id == series_id, SeriesMember.account_id == account_id)
        .with_for_update()
    )
    return found
