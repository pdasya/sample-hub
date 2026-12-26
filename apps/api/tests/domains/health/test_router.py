import asyncio

import pytest
from botocore.exceptions import EndpointConnectionError
from fastapi import FastAPI
from httpx2 import AsyncClient
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.health import service
from sample_hub_api.shared.files.store import get_file_store
from sample_hub_api.shared.http.session import get_engine


class FileStoreThatAnswers:
    async def ping(self) -> None:
        pass


class FileStoreThatIsDown:
    async def ping(self) -> None:
        raise EndpointConnectionError(endpoint_url="http://invented.example.com")


class FileStoreThatHangs:
    async def ping(self) -> None:
        await asyncio.Event().wait()


def connect(app: FastAPI, database_url: URL, file_store: object) -> None:
    engine = create_async_engine(database_url, poolclass=NullPool)
    app.dependency_overrides[get_engine] = lambda: engine
    app.dependency_overrides[get_file_store] = lambda: file_store


async def test_ready_when_everything_answers(
    app: FastAPI, client: AsyncClient, database_url: URL
) -> None:
    connect(app, database_url, FileStoreThatAnswers())

    response = await client.get("/api/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "file_store": "ok"},
    }


async def test_names_the_database_that_does_not_answer(
    app: FastAPI, client: AsyncClient, database_url: URL
) -> None:
    connect(app, database_url.set(database="invented_missing"), FileStoreThatAnswers())

    response = await client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "file_store": "ok"},
    }


@pytest.mark.parametrize("file_store", [FileStoreThatIsDown(), FileStoreThatHangs()])
async def test_names_the_file_store_that_does_not_answer(
    app: FastAPI,
    client: AsyncClient,
    database_url: URL,
    file_store: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "CHECK_TIMEOUT_S", 0.5)
    connect(app, database_url, file_store)

    response = await client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "ok", "file_store": "unavailable"},
    }
