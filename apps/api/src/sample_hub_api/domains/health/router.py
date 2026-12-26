"""Health endpoints. They work without signing in and reveal nothing but states."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncEngine

from sample_hub_api.domains.health.schemas import Readiness
from sample_hub_api.domains.health.service import check_readiness
from sample_hub_api.shared.files.store import FileStore, get_file_store
from sample_hub_api.shared.http.session import get_engine

router = APIRouter(tags=["health"])


@router.get(
    "/ready",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": Readiness,
            "description": "The database or the file store does not answer",
        }
    },
)
async def get_readiness(
    response: Response,
    engine: Annotated[AsyncEngine, Depends(get_engine)],
    file_store: Annotated[FileStore, Depends(get_file_store)],
) -> Readiness:
    """Checks that the database and the file store answer, and names the one that does not."""
    readiness = await check_readiness(engine, file_store)
    if readiness.status == "not_ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return readiness
