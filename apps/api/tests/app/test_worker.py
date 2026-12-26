"""The worker on a real queue. Its jobs are committed, so each test removes them."""

import logging
import smtplib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from email.message import EmailMessage
from importlib import resources
from typing import Any

import pytest
from sqlalchemy import URL, Row, delete, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.app.settings import Settings
from sample_hub_api.app.worker import TASKS, run_worker
from sample_hub_api.domains.password_reset.worker import send_changed_notice
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.jobs import RETRY_DELAYS, job_queue, queue_job
from tests.factories import make_account

EMAIL = "person@example.com"


class MailServer:
    """Stands in for the connection to the mail server."""

    messages: list[EmailMessage]
    failure: Exception | None = None

    def __init__(self, *_: object, **__: object) -> None:
        pass

    def __enter__(self) -> "MailServer":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def send_message(self, message: EmailMessage) -> None:
        if self.failure:
            raise self.failure
        self.messages.append(message)


@pytest.fixture
def mail_server(monkeypatch: pytest.MonkeyPatch) -> type[MailServer]:
    class Server(MailServer):
        messages: list[EmailMessage] = []

    monkeypatch.setattr(smtplib, "SMTP", Server)
    return Server


@pytest.fixture
def settings(database_url: URL) -> Settings:
    values: dict[str, Any] = {
        "database_url": database_url.render_as_string(hide_password=False),
        "web_url": "https://hub.example.com",
        "s3_endpoint_url": "http://files.example.com",
        "s3_region": "invented",
        "s3_bucket": "invented",
        "s3_access_key_id": "invented",
        "s3_secret_access_key": "invented",
        "smtp_host": "mail.example.com",
        "smtp_port": 25,
        "smtp_security": "none",
        "email_from": "hub@example.com",
    }
    return Settings(**values)


@asynccontextmanager
async def _open_session(database_url: URL) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def committed(database_url: URL) -> AsyncIterator[AsyncSession]:
    async with _open_session(database_url) as session:
        yield session
        await session.rollback()
        await session.execute(text("DELETE FROM procrastinate_periodic_defers"))
        await session.execute(text("DELETE FROM procrastinate_jobs"))
        await session.execute(text("DELETE FROM procrastinate_workers"))
        await session.execute(delete(Account))
        await session.commit()


async def _jobs(session: AsyncSession) -> list[Row[Any]]:
    # The periodic task can also have been added meanwhile.
    query = text(
        "SELECT status::text, attempts, args, scheduled_at - now() AS pause"
        " FROM procrastinate_jobs WHERE task_name = :name"
    )
    rows = (await session.execute(query, {"name": send_changed_notice.name})).all()
    await session.commit()
    return list(rows)


async def test_job_is_saved_with_its_change_and_sends_the_email(
    committed: AsyncSession, settings: Settings, mail_server: type[MailServer]
) -> None:
    account = await make_account(committed, email=EMAIL)
    await queue_job(committed, send_changed_notice, account_id=account.id)
    await committed.commit()
    (job,) = await _jobs(committed)

    await run_worker(settings, wait=False)

    assert job.args == {"account_id": str(account.id)}
    assert [message["To"] for message in mail_server.messages] == [EMAIL]
    assert await _jobs(committed) == []


async def test_job_of_a_change_that_was_not_saved_does_not_exist(committed: AsyncSession) -> None:
    account = await make_account(committed)
    await queue_job(committed, send_changed_notice, account_id=account.id)

    await committed.rollback()

    assert await _jobs(committed) == []


@pytest.mark.parametrize(
    ("failure", "status"),
    [
        (ConnectionRefusedError(f"invented text with {EMAIL}"), "todo"),
        (smtplib.SMTPRecipientsRefused({EMAIL: (451, b"Try later")}), "todo"),
        (smtplib.SMTPRecipientsRefused({EMAIL: (554, b"Relay access denied")}), "todo"),
        (smtplib.SMTPRecipientsRefused({EMAIL: (550, b"5.7.1 Relay denied")}), "todo"),
        (smtplib.SMTPRecipientsRefused({EMAIL: (550, b"5.1.8 Wrong sender")}), "todo"),
        (smtplib.SMTPRecipientsRefused({EMAIL: (550, b"5.1.1 No such mailbox")}), "failed"),
    ],
)
async def test_failed_email_is_sent_again_unless_the_address_is_refused_for_good(
    committed: AsyncSession,
    settings: Settings,
    mail_server: type[MailServer],
    caplog: pytest.LogCaptureFixture,
    failure: Exception,
    status: str,
) -> None:
    account = await make_account(committed, email=EMAIL)
    await queue_job(committed, send_changed_notice, account_id=account.id)
    await committed.commit()
    mail_server.failure = failure

    with caplog.at_level(logging.DEBUG):
        await run_worker(settings, wait=False)

    (job,) = await _jobs(committed)
    assert (job.status, job.attempts) == (status, 1)
    if status == "todo":
        assert 50 < job.pause.total_seconds() <= 60
    assert type(failure).__name__ in caplog.text
    assert EMAIL not in caplog.text


DEAD_WORKER = (
    "UPDATE procrastinate_workers SET last_heartbeat = now() - interval '1 minute'",
    "UPDATE procrastinate_jobs SET status = 'doing', attempts = :attempts, worker_id = :worker",
)
# The worker is alive, but it could not save how the job ended.
LOST_END = (
    "UPDATE procrastinate_jobs SET status = 'doing', attempts = :attempts, worker_id = :worker",
    "UPDATE procrastinate_events SET at = now() - interval '2 hours'",
)


@pytest.mark.parametrize("statements", [DEAD_WORKER, LOST_END])
@pytest.mark.parametrize("attempts", [0, len(RETRY_DELAYS)])
async def test_stalled_job_is_started_again_until_its_attempts_are_used_up(
    committed: AsyncSession,
    settings: Settings,
    mail_server: type[MailServer],
    statements: tuple[str, ...],
    attempts: int,
) -> None:
    account = await make_account(committed, email=EMAIL)
    await queue_job(committed, send_changed_notice, account_id=account.id)
    worker = await committed.scalar(
        text("INSERT INTO procrastinate_workers DEFAULT VALUES RETURNING id")
    )
    for statement in statements:
        values = {"attempts": attempts, "worker": worker} if ":worker" in statement else {}
        await committed.execute(text(statement), values)
    # Two at once, as after a time without any worker.
    await committed.execute(
        text(
            "INSERT INTO procrastinate_jobs (queue_name, task_name, args)"
            " SELECT 'default', 'jobs.restart_stalled', '{\"timestamp\": 0}'"
            " FROM generate_series(1, 2)"
        )
    )
    await committed.commit()

    # The first run can look for due jobs for the last time just before the restart.
    await run_worker(settings, wait=False)
    await run_worker(settings, wait=False)

    if attempts == 0:
        assert [message["To"] for message in mail_server.messages] == [EMAIL]
        assert await _jobs(committed) == []
    else:
        assert mail_server.messages == []
        assert [job.status for job in await _jobs(committed)] == ["failed"]


def test_worker_knows_every_task() -> None:
    # `builtin:` ones come with Procrastinate.
    names = {name for name in job_queue.tasks if not name.startswith(("builtin", "procrastinate."))}

    assert names == {task.name for task in TASKS}


def test_tables_of_the_queue_fit_the_installed_version() -> None:
    """If this fails after an update, add a migration with the newer files and name the last one."""
    files = resources.files("procrastinate.sql.migrations").iterdir()

    assert max(file.name for file in files if file.name.endswith(".sql")) == (
        "03.12.00_51_post_drop_id_lock_index.sql"
    )
