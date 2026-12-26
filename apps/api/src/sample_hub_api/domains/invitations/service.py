"""Inviting people into a shared workspace, and their answers.

Whoever changes the members or invitations of a workspace first locks its row, so that an answer, a
new invitation and a revocation of the same one wait for each other.
"""

from collections.abc import Sequence
from datetime import timedelta
from math import ceil
from uuid import UUID

from sqlalchemy import Interval, Row, func, select, type_coerce
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.invitations.worker import send_invitation
from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.access.workspaces import lock_members
from sample_hub_api.shared.auth.attempts import count_email
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.workspaces import (
    INVITATION_LIFETIME,
    Invitation,
    InvitationOutcome,
    Workspace,
    WorkspaceMember,
)
from sample_hub_api.shared.events import Change, record_event
from sample_hub_api.shared.jobs import queue_job

# Anyone can create an account and a workspace, so without a limit anyone could send emails to
# thousands of strangers in our name.
MAX_INVITATIONS = 50
INVITATIONS_WINDOW = timedelta(days=1)


class PersonalWorkspaceError(Exception):
    """A personal workspace is open to nobody but its owner."""


class NotAllowedError(Exception):
    """The right to manage the members was lost after the request was checked."""


class AlreadyMemberError(Exception):
    pass


class TooManyInvitationsError(Exception):
    def __init__(self, remaining: timedelta) -> None:
        super().__init__("Too many invitations from this person")
        self.retry_after_s = ceil(remaining.total_seconds())


class InvitationNotFoundError(Exception):
    pass


class WrongAccountError(Exception):
    """The invitation is for another address."""


class InvitationEndedError(Exception):
    """Answered, revoked, replaced or expired."""


async def invite(
    session: AsyncSession, actor: Account, workspace: Workspace, email: str, role: Role
) -> Invitation:
    """An open invitation of the same address is replaced, so inviting again also sends it again."""
    if workspace.is_personal:
        raise PersonalWorkspaceError
    await count_email(session, email)
    await _check_limit(session, actor.id)
    await _lock_workspace(session, workspace.id)
    members = await lock_members(session, workspace.id)
    member = members.get(actor.id)
    if member is None or not may(Role(member.role), Action.MANAGE):
        raise NotAllowedError
    invited_id = await session.scalar(
        select(Account.id).where(func.lower(Account.email) == email.lower())
    )
    if invited_id in members:
        raise AlreadyMemberError

    changes = []
    replaced = await session.scalar(
        select(Invitation)
        .where(
            Invitation.workspace_id == workspace.id,
            func.lower(Invitation.email) == email.lower(),
            Invitation.outcome.is_(None),
        )
        .with_for_update()
    )
    if replaced is not None:
        changes.append(_end(replaced, InvitationOutcome.REPLACED))
        # Before the new row, because only one can be open.
        await session.flush()
    invitation = Invitation(
        workspace_id=workspace.id,
        email=email,
        role=role,
        invited_by_id=actor.id,
        expires_at=func.now() + INVITATION_LIFETIME,
    )
    session.add(invitation)
    await session.flush()
    # The database worked it out, and SQLAlchemy reads such a value only when asked.
    await session.refresh(invitation, ["expires_at"])
    # Without the address: it may belong to a stranger, and an event can never be deleted.
    new = {"workspace_id": workspace.id, "role": role, "expires_at": invitation.expires_at}
    changes.append(Change(kind="invitation", id=invitation.id, old=None, new=new))
    record_event(session, actor_id=actor.id, action="invitation.created", changes=changes)
    await queue_job(session, send_invitation, invitation_id=invitation.id)
    await session.commit()
    return invitation


async def list_open_invitations(
    session: AsyncSession, workspace_id: UUID
) -> Sequence[Row[Invitation, str]]:
    query = (
        select(Invitation, Account.name)
        .join(Account, Account.id == Invitation.invited_by_id)
        .where(Invitation.workspace_id == workspace_id, Invitation.outcome.is_(None))
        .order_by(Invitation.id)
    )
    return (await session.execute(query)).all()


async def revoke(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, invitation_id: UUID
) -> None:
    await _lock_workspace(session, workspace_id)
    member = (await lock_members(session, workspace_id)).get(actor_id)
    if member is None or not may(Role(member.role), Action.MANAGE):
        raise NotAllowedError
    invitation = await session.scalar(
        select(Invitation)
        .where(
            Invitation.id == invitation_id,
            Invitation.workspace_id == workspace_id,
            Invitation.outcome.is_(None),
        )
        .with_for_update()
    )
    if invitation is None:
        raise InvitationNotFoundError
    change = _end(invitation, InvitationOutcome.REVOKED)
    record_event(session, actor_id=actor_id, action="invitation.revoked", changes=[change])
    await session.commit()


async def find_invitation(
    session: AsyncSession, invitation_id: UUID
) -> Row[Invitation, bool, str, str, str]:
    """With whether it has expired, the name of the workspace, and who sent it."""
    found = (
        await session.execute(
            select(
                Invitation,
                Invitation.expires_at <= func.now(),
                func.coalesce(Workspace.name, ""),
                Account.name,
                Account.email,
            )
            .join(Workspace, Workspace.id == Invitation.workspace_id)
            .join(Account, Account.id == Invitation.invited_by_id)
            .where(Invitation.id == invitation_id)
        )
    ).one_or_none()
    if found is None:
        raise InvitationNotFoundError
    return found


async def accept(session: AsyncSession, account: Account, invitation_id: UUID) -> UUID:
    """Returns the id of the workspace that is open to the person now."""
    invitation = await _lock_open_invitation(session, account, invitation_id)
    member = WorkspaceMember(
        workspace_id=invitation.workspace_id, account_id=account.id, role=invitation.role
    )
    session.add(member)
    ended = _end(invitation, InvitationOutcome.ACCEPTED)
    await session.flush()
    joined = Change(
        kind="workspace_member",
        id=member.id,
        old=None,
        new={
            "workspace_id": member.workspace_id,
            "account_id": member.account_id,
            "role": member.role,
        },
    )
    record_event(
        session, actor_id=account.id, action="invitation.accepted", changes=[ended, joined]
    )
    await session.commit()
    return invitation.workspace_id


async def decline(session: AsyncSession, account: Account, invitation_id: UUID) -> None:
    invitation = await _lock_open_invitation(session, account, invitation_id)
    change = _end(invitation, InvitationOutcome.DECLINED)
    record_event(session, actor_id=account.id, action="invitation.declined", changes=[change])
    await session.commit()


async def _check_limit(session: AsyncSession, account_id: UUID) -> None:
    # Simultaneous invitations of one person wait here, or they could pass the limit together.
    await session.execute(
        select(Account.id).where(Account.id == account_id).with_for_update(key_share=True)
    )
    remaining = await session.scalar(
        select(type_coerce(Invitation.created_at + INVITATIONS_WINDOW - func.now(), Interval))
        .where(
            Invitation.invited_by_id == account_id,
            Invitation.created_at > func.now() - INVITATIONS_WINDOW,
        )
        .order_by(Invitation.created_at.desc())
        .offset(MAX_INVITATIONS - 1)
        .limit(1)
    )
    if remaining is not None:
        raise TooManyInvitationsError(remaining)


async def _lock_workspace(session: AsyncSession, workspace_id: UUID) -> None:
    await session.execute(
        select(Workspace.id).where(Workspace.id == workspace_id).with_for_update(key_share=True)
    )


async def _lock_open_invitation(
    session: AsyncSession, account: Account, invitation_id: UUID
) -> Invitation:
    """Checks that this person may answer it."""
    found = (
        await session.execute(
            select(Invitation.workspace_id, Invitation.email).where(Invitation.id == invitation_id)
        )
    ).one_or_none()
    if found is None:
        raise InvitationNotFoundError
    workspace_id, email = found
    if email.lower() != account.email.lower():
        raise WrongAccountError
    await _lock_workspace(session, workspace_id)
    invitation: Invitation | None = await session.scalar(
        select(Invitation)
        .where(
            Invitation.id == invitation_id,
            Invitation.outcome.is_(None),
            Invitation.expires_at > func.now(),
        )
        .with_for_update()
    )
    if invitation is None:
        raise InvitationEndedError
    return invitation


def _end(invitation: Invitation, outcome: InvitationOutcome) -> Change:
    invitation.outcome = outcome
    where = {"workspace_id": invitation.workspace_id, "role": invitation.role}
    return Change(
        kind="invitation",
        id=invitation.id,
        old={**where, "outcome": None},
        new={**where, "outcome": outcome},
    )
