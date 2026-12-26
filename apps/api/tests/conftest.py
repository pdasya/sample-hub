"""Fixtures for tests on a real PostgreSQL.

`TEST_DATABASE_URL` names the server. Each run creates its own database and its own role there and
drops them at the end, so the database named in the setting is only connected to, never changed.
What stays on the server is the role `sample_hub_api`, which the migrations create.
"""

import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import cast
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from procrastinate import JobContext
from procrastinate.jobs import Job
from psycopg import sql
from sqlalchemy import URL, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.app.main import create_app
from sample_hub_api.shared.email.content import Email
from sample_hub_api.shared.email.mailer import Mailer
from sample_hub_api.shared.http.mailer import get_mailer
from sample_hub_api.shared.http.session import get_session
from sample_hub_api.shared.http.sign_in import SessionCookie, get_session_cookie
from sample_hub_api.shared.jobs import WorkerResources, job_queue

DEFAULT_SERVER_URL = "postgresql+psycopg://sample_hub:sample_hub@localhost:5432/sample_hub"
POSTGRES_MAJOR = 18
ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


def _connect(server_url: URL) -> psycopg.Connection:
    dsn = server_url.set(drivername="postgresql").render_as_string(hide_password=False)
    try:
        return psycopg.connect(dsn, autocommit=True, connect_timeout=5)
    except psycopg.OperationalError as error:
        pytest.exit(
            f"The tests need PostgreSQL {POSTGRES_MAJOR} at {server_url!r}. "
            f"Start it or set TEST_DATABASE_URL, see README.md.\n{error}",
            returncode=1,
        )


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


def alembic_config(database_url: URL) -> Config:
    config = Config(ALEMBIC_INI)
    url = database_url.render_as_string(hide_password=False)
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@contextmanager
def new_database() -> Iterator[URL]:
    """An empty database of its own, dropped at the end."""
    server_url = make_url(os.environ.get("TEST_DATABASE_URL") or DEFAULT_SERVER_URL)
    name = f"sample_hub_test_{uuid4().hex}"
    with _connect(server_url) as server:
        major = server.info.server_version // 10_000
        if major != POSTGRES_MAJOR:
            pytest.exit(f"The tests need PostgreSQL {POSTGRES_MAJOR}, found {major}.", returncode=1)
        server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            yield server_url.set(database=name)
        finally:
            # FORCE also closes connections that a failed test left open.
            server.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture(scope="session")
def owner_url() -> Iterator[URL]:
    """A database that only this run uses, with the tables that the migrations create.

    This address signs in as the owner of the tables, whom no grant limits.
    """
    with new_database() as url:
        command.upgrade(alembic_config(url), "head")
        yield url


@pytest.fixture(scope="session")
def database_url(owner_url: URL) -> Iterator[URL]:
    """The same database with the rights of the API.

    A role of its own, because a password for `sample_hub_api` would replace the one that the local
    API signs in with.
    """
    name, password = f"sample_hub_test_{uuid4().hex}", uuid4().hex
    role = sql.Identifier(name)
    with _connect(owner_url) as owner:
        owner.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} IN ROLE sample_hub_api").format(
                role, password
            )
        )
        try:
            yield owner_url.set(username=name, password=password)
        finally:
            owner.execute(sql.SQL("DROP ROLE {}").format(role))


@pytest.fixture
async def session(database_url: URL) -> AsyncIterator[AsyncSession]:
    """commit() inside a service only ends a savepoint; the outer transaction is rolled back."""
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        await transaction.rollback()
    await engine.dispose()


class Outbox:
    """Stands in for the Mailer and keeps the emails."""

    def __init__(self) -> None:
        self.emails: list[Email] = []

    def send_soon(self, email: Email) -> None:
        self.emails.append(email)

    async def send(self, email: Email) -> None:
        self.emails.append(email)

    def last_code(self) -> str:
        """The code in the newest email."""
        (code,) = re.findall(r"\b\d{6}\b", self.emails[-1].as_text())
        return str(code)


@pytest.fixture
def outbox() -> Outbox:
    return Outbox()


type RunJobs = Callable[[], Awaitable[None]]


@pytest.fixture
def run_jobs(session: AsyncSession, outbox: Outbox) -> RunJobs:
    """Runs the jobs that were added in the transaction of the test. No worker can see them."""

    async def run() -> None:
        sessions = async_sessionmaker(
            await session.connection(),
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        resources = WorkerResources(
            sessions=sessions, mailer=cast(Mailer, outbox), web_url="https://hub.example.com"
        )
        jobs = await session.execute(
            text("DELETE FROM procrastinate_jobs WHERE status = 'todo' RETURNING *")
        )
        for row in sorted(jobs.mappings().all(), key=lambda row: row["id"]):
            job = Job.from_row({**row, "queueing_lock": None})
            context = JobContext(
                app=job_queue,
                job=job,
                start_timestamp=0,
                additional_context=resources.as_context(),
                abort_reason=lambda: None,
            )
            await job_queue.tasks[job.task_name](context, **job.task_kwargs)

    return run


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
async def client(app: FastAPI, session: AsyncSession, outbox: Outbox) -> AsyncIterator[AsyncClient]:
    async def open_request_session() -> AsyncIterator[AsyncSession]:
        # A session of its own, as in the application: what a service does not commit is lost.
        async with AsyncSession(
            bind=await session.connection(),
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as request_session:
            yield request_session

    app.dependency_overrides[get_session] = open_request_session
    app.dependency_overrides[get_mailer] = lambda: outbox
    app.dependency_overrides[get_session_cookie] = lambda: SessionCookie(is_secure=True)
    # Over HTTPS, or the client would not send the Secure cookie back.
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client
