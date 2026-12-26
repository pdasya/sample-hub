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
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from procrastinate import App, BaseRetryStrategy, JobContext, PsycopgConnector, RetryDecision
from procrastinate.exceptions import ConnectorException
from procrastinate.jobs import Job, Status
from procrastinate.tasks import Task
from sqlalchemy import Interval, bindparam, func, select, text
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
            # The worker was stopped, so there is nothing to wait for. Procrastinate still counts it
            # as an attempt.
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
    # Without a slash at the end.
    web_url: str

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


# Longer than any job takes. Then its worker is alive, but could not save how the job ended.
MAX_JOB_DURATION = timedelta(hours=1)
# Any number that nothing else in this database uses for an advisory lock.
_RESTART_LOCK = 7_301_224

_STALLED_JOBS = text("""
    SELECT job.id, job.task_name, job.attempts
    FROM procrastinate_jobs AS job
    LEFT JOIN procrastinate_workers AS worker ON worker.id = job.worker_id
    WHERE job.status = 'doing' AND (
        worker.id IS NULL
        OR worker.last_heartbeat < now() - interval '30 seconds'
        OR (
            SELECT max(at) FROM procrastinate_events
            WHERE job_id = job.id AND type = 'started'
        ) < now() - :max_duration
    )
    ORDER BY job.id
""").bindparams(bindparam("max_duration", MAX_JOB_DURATION, Interval))


@job_queue.periodic(cron="*/5 * * * *")
@job_queue.task(
    name="jobs.restart_stalled", queueing_lock="jobs.restart_stalled", pass_context=True
)
async def restart_stalled_jobs(context: JobContext, timestamp: int) -> None:
    """Starts jobs again whose worker was killed. Nothing else would ever finish them."""
    manager = context.app.job_manager
    async with WorkerResources.of(context).sessions() as session:
        # Two at a time could put back a job that the first one has already started again.
        if not await session.scalar(select(func.pg_try_advisory_xact_lock(_RESTART_LOCK))):
            return
        for job_id, task_name, attempts in (await session.execute(_STALLED_JOBS)).all():
            try:
                if attempts < len(RETRY_DELAYS):
                    _logger.warning("Restarting the stalled job %s: %s", job_id, task_name)
                    await manager.retry_job_by_id_async(job_id, retry_at=datetime.now(UTC))
                else:
                    # It may be the job that stops the worker each time.
                    _logger.error("Giving up the stalled job %s: %s", job_id, task_name)
                    await manager.finish_job_by_id_async(job_id, Status.FAILED, delete_job=False)
            except ConnectorException:
                # It ended in the meantime. The others still have to start.
                _logger.exception("Could not restart the job %s", job_id)
