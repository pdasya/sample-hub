"""Every error has one format. The routes and values are invented."""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI, HTTPException
from httpx2 import ASGITransport, AsyncClient
from pydantic import BaseModel

from sample_hub_api.shared.errors import ApiError

SECRET = "invented-secret"


class InventedSignIn(BaseModel):
    password: int


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    @app.get("/invented/refused/{status_code}")
    async def refuse(status_code: int) -> None:
        raise HTTPException(status_code, "Refused", headers={"X-Invented": "kept"})

    @app.get("/invented/conflict")
    async def conflict() -> None:
        raise ApiError(409, "edit_conflict", "The sample was changed by someone else")

    @app.get("/invented/failure")
    async def fail() -> None:
        raise RuntimeError(SECRET)

    @app.post("/invented/sign-in")
    async def sign_in(body: InventedSignIn) -> None: ...

    # Otherwise the transport raises the error of the route instead of returning the answer.
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.parametrize(
    ("status_code", "code"), [(403, "forbidden"), (404, "not_found"), (418, "http_error")]
)
async def test_http_exception_gets_the_code_of_its_status(
    client: AsyncClient, status_code: int, code: str
) -> None:
    response = await client.get(f"/invented/refused/{status_code}")

    assert response.status_code == status_code
    assert response.json() == {"code": code, "message": "Refused", "details": []}
    assert response.headers["x-invented"] == "kept"


async def test_answer_that_may_have_no_body_stays_empty(client: AsyncClient) -> None:
    response = await client.get("/invented/refused/304")

    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["x-invented"] == "kept"


async def test_unknown_address_and_method_have_the_format(client: AsyncClient) -> None:
    missing = await client.get("/api/invented")
    wrong_method = await client.post("/api/ready")

    assert (missing.status_code, missing.json()["code"]) == (404, "not_found")
    assert (wrong_method.status_code, wrong_method.json()["code"]) == (405, "http_error")
    assert wrong_method.headers["allow"] == "GET"


async def test_route_reports_its_own_code(client: AsyncClient) -> None:
    response = await client.get("/invented/conflict")

    assert response.status_code == 409
    assert response.json() == {
        "code": "edit_conflict",
        "message": "The sample was changed by someone else",
        "details": [],
    }


async def test_wrong_input_is_named_without_the_submitted_value(client: AsyncClient) -> None:
    response = await client.post("/invented/sign-in", json={"password": SECRET})

    body = response.json()
    assert response.status_code == 422
    assert body["code"] == "validation_error"
    assert [(d["location"], d["code"]) for d in body["details"]] == [
        (["body", "password"], "int_parsing")
    ]
    assert SECRET not in response.text


async def test_unexpected_failure_does_not_reveal_its_reason(client: AsyncClient) -> None:
    response = await client.get("/invented/failure")

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": "Internal server error",
        "details": [],
    }
