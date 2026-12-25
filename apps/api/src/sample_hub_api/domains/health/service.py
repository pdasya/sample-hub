"""Checks of what the API depends on."""

import asyncio
import logging
from collections.abc import Awaitable

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from sample_hub_api.domains.health.schemas import CheckResult, Readiness, ReadinessChecks
from sample_hub_api.shared.db.engine import ping_database
from sample_hub_api.shared.files.store import FileStore

CHECK_TIMEOUT_S = 3.0

logger = logging.getLogger(__name__)


async def check_readiness(engine: AsyncEngine, file_store: FileStore) -> Readiness:
    database, files = await asyncio.gather(
        _check("database", ping_database(engine)),
        _check("file_store", file_store.ping()),
    )
    return Readiness(
        status="ready" if database == files == "ok" else "not_ready",
        checks=ReadinessChecks(database=database, file_store=files),
    )


async def _check(name: str, ping: Awaitable[None]) -> CheckResult:
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_S):
            await ping
    except (SQLAlchemyError, BotoCoreError, ClientError, OSError) as error:
        # The response is public, so the reason goes only to the log. TimeoutError is an OSError.
        logger.warning("Readiness check failed: %s: %s: %s", name, type(error).__name__, error)
        return "unavailable"
    return "ok"
