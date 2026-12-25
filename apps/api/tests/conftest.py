"""Fixtures for tests on a real PostgreSQL.

`TEST_DATABASE_URL` names the server. Each run creates its own database there and drops it at the
end, so the database named in the setting is only connected to, never changed.
"""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from psycopg import sql
from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.app.main import create_app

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


@pytest.fixture(scope="session")
def database_url() -> Iterator[URL]:
    """A database that only this run uses, with the tables that the migrations create."""
    server_url = make_url(os.environ.get("TEST_DATABASE_URL") or DEFAULT_SERVER_URL)
    name = f"sample_hub_test_{uuid4().hex}"
    with _connect(server_url) as server:
        major = server.info.server_version // 10_000
        if major != POSTGRES_MAJOR:
            pytest.exit(f"The tests need PostgreSQL {POSTGRES_MAJOR}, found {major}.", returncode=1)
        server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            url = server_url.set(database=name)
            command.upgrade(alembic_config(url), "head")
            yield url
        finally:
            # FORCE also closes connections that a failed test left open.
            server.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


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


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
