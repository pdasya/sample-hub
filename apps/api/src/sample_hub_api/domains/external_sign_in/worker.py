"""Jobs of signing in with another service."""

from uuid import UUID

from procrastinate import JobContext
from sqlalchemy import select

from sample_hub_api.domains.external_sign_in.emails import linked_email
from sample_hub_api.shared.db.accounts import Account, ExternalAccount, Provider
from sample_hub_api.shared.jobs import RetryWithPauses, WorkerResources, job_queue


@job_queue.task(
    name="external_sign_in.send_linked_notice", pass_context=True, retry=RetryWithPauses()
)
async def send_linked_notice(context: JobContext, external_account_id: str) -> None:
    """Tells the owner of the account that another service opens it now."""
    resources = WorkerResources.of(context)
    async with resources.sessions() as session:
        found = (
            await session.execute(
                select(Account.email, ExternalAccount.provider)
                .join(ExternalAccount, ExternalAccount.account_id == Account.id)
                .where(ExternalAccount.id == UUID(external_account_id))
            )
        ).one_or_none()
    # None if it was disconnected before the job ran.
    if found is not None:
        address, provider = found
        await resources.mailer.send(linked_email(address, provider=Provider(provider).label))
