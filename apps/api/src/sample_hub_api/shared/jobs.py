"""Work that has to happen after a change was saved, also if it fails at first or the API restarts.

A job is a row in PostgreSQL, added in the transaction of the change. The worker, a process of its
own (`app/worker.py`), runs it. A job can run twice, for example if the worker is killed right after
the work, so running it again must do no harm.

The tasks of a domain are in its `worker.py`. Their arguments are stored and logged, so they are
only ids: never an email address, a code or a token.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from procrastinate import App, BaseRetryStrategy, JobContext, PsycopgConnector, RetryDecision
from procrastinate.jobs import Job
from procrastinate.tasks import Task
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from sample_hub_api.shared.email.mailer import EmailNotSentError, Mailer

_logger = logging.getLogger(__name__)

# The list of tasks. It has no address of a database: the API adds jobs through the connection of
# its session, and the worker opens this with a pool of its own.
job_queue = App(connector=PsycopgConnector())

# Together almost a day, so that a mail server that is down overnight loses nothing.
RETRY_DELAYS = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(hours=1),
    timedelta(hours=3),
    timedelta(hours=6),
    timedelta(hours=12),
)


class RetryWithPauses(BaseRetryStrategy):
    def get_retry_decision(self, *, exception: BaseException, job: Job) -> RetryDecision | None:
        if isinstance(exception, asyncio.CancelledError):
            # The worker was stopped, which says nothing about the job.
            return RetryDecision()
        if isinstance(exception, EmailNotSentError) and exception.is_permanent:
            return None
        if job.attempts >= len(RETRY_DELAYS):
            return None
        return RetryDecision(
            retry_in={"seconds": int(RETRY_DELAYS[job.attempts].total_seconds())},
        )


@dataclass(frozen=True, slots=True)
class WorkerResources:
    """What the worker opens at its start and every task can use."""

    sessions: async_sessionmaker[AsyncSession]
    mailer: Mailer

    def as_context(self) -> dict[str, Any]:
        return {"resources": self}

    @staticmethod
    def of(context: JobContext) -> "WorkerResources":
        resources: WorkerResources = context.additional_context["resources"]
        return resources


async def queue_job(session: AsyncSession, task: Task[Any, Any, Any], **ids: UUID) -> None:
    """Adds the job to the transaction of the session. The service commits it with its change."""
    connection = await (await session.connection()).get_raw_connection()
    arguments = {name: str(value) for name, value in ids.items()}
    await task.configure(connection=connection.driver_connection).defer_async(**arguments)


@job_queue.periodic(cron="*/5 * * * *")
@job_queue.task(
    name="jobs.restart_stalled", queueing_lock="jobs.restart_stalled", pass_context=True
)
async def restart_stalled_jobs(context: JobContext, timestamp: int) -> None:
    """Starts jobs again whose worker was killed. Nothing else would ever finish them."""
    manager = context.app.job_manager
    for job in await manager.get_stalled_jobs():
        _logger.warning("Restarting job %s of a stopped worker: %s", job.id, job.task_name)
        await manager.retry_job(job)
