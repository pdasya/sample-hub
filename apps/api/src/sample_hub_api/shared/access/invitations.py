"""Ending invitations. The caller records the changes in an event and commits."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.workspaces import Invitation, InvitationOutcome
from sample_hub_api.shared.events import Change


def end_invitation(invitation: Invitation, outcome: InvitationOutcome) -> Change:
    invitation.outcome = outcome
    where = {"workspace_id": invitation.workspace_id, "role": invitation.role}
    return Change(
        kind="invitation",
        id=invitation.id,
        old={**where, "outcome": None},
        new={**where, "outcome": outcome},
    )


async def revoke_invitations_of(
    session: AsyncSession, workspace_id: UUID, account_id: UUID
) -> list[Change]:
    """For someone who stops being an owner.

    Otherwise they could come back as an owner through an invitation to another address of theirs.
    Call it after `lock_members()`.
    """
    query = (
        select(Invitation)
        .where(
            Invitation.workspace_id == workspace_id,
            Invitation.invited_by_id == account_id,
            Invitation.outcome.is_(None),
        )
        .order_by(Invitation.id)
        .with_for_update()
    )
    return [
        end_invitation(invitation, InvitationOutcome.REVOKED)
        for invitation in await session.scalars(query)
    ]
