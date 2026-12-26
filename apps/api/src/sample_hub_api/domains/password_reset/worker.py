"""Jobs of resetting a password."""

from uuid import UUID

from procrastinate import JobContext
from sqlalchemy import select

from sample_hub_api.domains.password_reset.emails import password_changed_email
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.jobs import RetryWithPauses, WorkerResources, job_queue


@job_queue.task(
    name="password_reset.send_changed_notice", pass_context=True, retry=RetryWithPauses()
)
async def send_changed_notice(context: JobContext, account_id: str) -> None:
    """Tells the owner of the account that the password was changed."""
    resources = WorkerResources.of(context)
    async with resources.sessions() as session:
        address = await session.scalar(select(Account.email).where(Account.id == UUID(account_id)))
    if address is not None:
        await resources.mailer.send(password_changed_email(address))
