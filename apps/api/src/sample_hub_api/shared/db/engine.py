"""The database engine, one for the whole application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


@asynccontextmanager
async def open_engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    """Does not connect yet, so the API also starts while the database is down."""
    # pool_pre_ping replaces connections that broke when the database restarted.
    # hide_parameters keeps the values of a statement out of errors and logs. PostgreSQL can still
    # quote a refused row, so a secret has to be checked before it is sent.
    engine = create_async_engine(database_url, pool_pre_ping=True, hide_parameters=True)
    try:
        yield engine
    finally:
        await engine.dispose()


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # With the default, reading an attribute after commit() queries again and fails under async.
    return async_sessionmaker(engine, expire_on_commit=False)


def get_engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


async def ping_database(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
