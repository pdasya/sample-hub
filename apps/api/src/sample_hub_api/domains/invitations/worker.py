"""Jobs of invitations."""

from uuid import UUID

from procrastinate import JobContext
from sqlalchemy import func, select, update

from sample_hub_api.domains.invitations.emails import invitation_email
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.workspaces import INVITATION_LIFETIME, Invitation
from sample_hub_api.shared.jobs import RetryWithPauses, WorkerResources, job_queue


@job_queue.task(name="invitations.send", pass_context=True, retry=RetryWithPauses())
async def send_invitation(context: JobContext, invitation_id: str) -> None:
    """Sends the email, unless it was sent or the invitation has ended in the meantime."""
    resources = WorkerResources.of(context)
    id_ = UUID(invitation_id)
    async with resources.sessions() as session:
        found = (
            await session.execute(
                select(Invitation.email, Account.email)
                .join(Account, Account.id == Invitation.invited_by_id)
                .where(
                    Invitation.id == id_,
                    Invitation.outcome.is_(None),
                    Invitation.expires_at > func.now(),
                    Invitation.email_sent_at.is_(None),
                )
            )
        ).one_or_none()
        # Ends the transaction: sending can take a while.
        await session.commit()
        if found is None:
            return
        address, invited_by_email = found
        await resources.mailer.send(
            invitation_email(
                address,
                f"{resources.web_url}/invitations/{id_}",
                invited_by_email=invited_by_email,
                valid_days=INVITATION_LIFETIME.days,
            )
        )
        await session.execute(
            update(Invitation)
            .where(Invitation.id == id_, Invitation.email_sent_at.is_(None))
            .values(email_sent_at=func.now())
        )
        await session.commit()
