"""Access to series.

A person can have a role in a series in two ways, and the higher one applies:

- directly: as its owner, or because the owner gave them a role;
- through the workspace: as much as the series is open to the group, but never more than their role
  in the workspace allows.

Whoever may not open the workspace has no access to its series, whatever else is stored.
"""

from uuid import UUID

from sqlalchemy import ColumnElement, Select, Subquery, and_, case, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Action, Role, roles_that_may
from sample_hub_api.shared.access.workspaces import workspace_roles
from sample_hub_api.shared.db.samples import GroupAccess, Series, SeriesMember
from sample_hub_api.shared.events import Change


def series_roles() -> Subquery:
    """One row for each series and each person who may open its workspace. Filter it by person or by
    series.

    `role` is the one that applies, and empty if the series is closed to the person. `direct_role`
    and `group_role` say where it comes from.
    """
    people = workspace_roles()
    direct_role = case(
        (Series.owner_id == people.c.account_id, Role.OWNER.value), else_=SeriesMember.role
    )
    others = workspace_roles()
    has_owner = exists().where(
        others.c.workspace_id == Series.workspace_id, others.c.account_id == Series.owner_id
    )
    group_role = case(
        # First, so that nothing below opens a closed series. Whoever may remove its owner from the
        # workspace must not get into it that way.
        (Series.group_access == GroupAccess.NONE, None),
        (
            or_(
                and_(
                    _role_may(people.c.role, Action.EDIT),
                    Series.group_access == GroupAccess.EDIT,
                ),
                # Not the role of an owner: what they give to themselves would stay after the owner
                # of the series has come back and closed it.
                and_(_role_may(people.c.role, Action.MANAGE), ~has_owner),
            ),
            Role.EDITOR.value,
        ),
        else_=Role.VIEWER.value,
    )
    # The highest role comes first in `Role`.
    role = case(*((or_(direct_role == role, group_role == role), role.value) for role in Role))
    return (
        select(
            Series.id.label("series_id"),
            Series.workspace_id,
            people.c.account_id,
            direct_role.label("direct_role"),
            group_role.label("group_role"),
            role.label("role"),
        )
        .join(people, people.c.workspace_id == Series.workspace_id)
        .outerjoin(
            SeriesMember,
            and_(
                SeriesMember.series_id == Series.id, SeriesMember.account_id == people.c.account_id
            ),
        )
        .subquery()
    )


def _role_may(role: ColumnElement[str], action: Action) -> ColumnElement[bool]:
    return role.in_([allowed.value for allowed in roles_that_may(action)])


def open_series_ids(account_id: UUID) -> Select[UUID]:
    """For every query about data inside series: `series_id.in_(open_series_ids(…))`.

    Only for reading: it also returns series where the person is a Viewer.
    """
    roles = series_roles()
    return select(roles.c.series_id).where(
        roles.c.account_id == account_id, roles.c.role.is_not(None)
    )


async def find_series_role(
    session: AsyncSession, account_id: UUID, workspace_id: UUID, series_id: UUID
) -> Role | None:
    """None if the series is closed to this person, is in another workspace or does not exist."""
    roles = series_roles()
    role = await session.scalar(
        select(roles.c.role).where(
            roles.c.series_id == series_id,
            roles.c.workspace_id == workspace_id,
            roles.c.account_id == account_id,
        )
    )
    return Role(role) if role else None


def member_state(member: SeriesMember) -> dict[str, object]:
    """For an event. A removed role has no row any more, so the event itself says whose it was."""
    return {
        "series_id": member.series_id,
        "account_id": member.account_id,
        "role": member.role,
    }


async def remove_series_roles_of(
    session: AsyncSession, workspace_id: UUID, account_id: UUID
) -> list[Change]:
    """For someone who leaves the workspace. Otherwise they would have the roles again as soon as
    they are invited again.

    Call it after `lock_members()`. The caller records the changes in an event and commits.
    """
    query = (
        select(SeriesMember)
        .where(SeriesMember.workspace_id == workspace_id, SeriesMember.account_id == account_id)
        .order_by(SeriesMember.id)
        .with_for_update()
    )
    members = (await session.scalars(query)).all()
    for member in members:
        await session.delete(member)
    # The database refuses to remove a member of the workspace before them.
    await session.flush()
    return [
        Change(kind="series_member", id=member.id, old=member_state(member), new=None)
        for member in members
    ]
