"""The process that runs the stored jobs: `python -m sample_hub_api.app.worker`.

More than one can run at the same time. Each job goes to one of them.
"""

import asyncio
import logging

from procrastinate import PsycopgConnector
from sqlalchemy import make_url

from sample_hub_api.app.settings import Settings, open_configured_mailer
from sample_hub_api.domains.external_sign_in.worker import send_linked_notice
from sample_hub_api.domains.invitations.worker import send_invitation
from sample_hub_api.domains.password_reset.worker import send_changed_notice
from sample_hub_api.shared.db.engine import create_sessionmaker, open_engine
from sample_hub_api.shared.jobs import WorkerResources, job_queue, restart_stalled_jobs

# Importing a task adds it to the queue. The worker does not know a task that is missing here.
TASKS = (restart_stalled_jobs, send_changed_notice, send_invitation, send_linked_notice)

# Jobs wait for the mail server most of the time.
_CONCURRENCY = 4
# Docker kills a container 10 s after asking it to stop. A job that is not finished by then is
# started again later.
_FINISH_TIMEOUT_S = 5


async def run_worker(settings: Settings, *, wait: bool = True) -> None:
    """Without `wait` it stops when no job is due."""
    database_url = settings.database_url.get_secret_value()
    url = make_url(database_url)
    # Not as one address: an error about a malformed one can quote the password.
    connector = PsycopgConnector(
        kwargs={**url.translate_connect_args(username="user", database="dbname"), **url.query}
    )
    async with (
        open_engine(database_url) as engine,
        open_configured_mailer(settings) as mailer,
    ):
        resources = WorkerResources(
            sessions=create_sessionmaker(engine),
            mailer=mailer,
            web_url=str(settings.web_url).rstrip("/"),
        )
        with job_queue.replace_connector(connector):
            async with job_queue.open_async():
                await job_queue.run_worker_async(
                    wait=wait,
                    concurrency=_CONCURRENCY,
                    shutdown_graceful_timeout=_FINISH_TIMEOUT_S,
                    # A failed one stays, so that somebody can find out what was not done.
                    delete_jobs="successful",
                    additional_context=resources.as_context(),
                )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    asyncio.run(run_worker(Settings()))  # pyright: ignore[reportCallIssue]
