"""Rules that keep the generated web types exact and stable."""

from collections.abc import Iterator
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from sample_hub_api.app.main import create_app
from sample_hub_api.shared.schemas import ResponseModel

METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
SCHEMA_PREFIX = "#/components/schemas/"


class InventedQuantity(ResponseModel):
    value: float
    unit: str = "K"


class InventedRequest(BaseModel):
    unit: str = "K"


class InventedPlainResponse(BaseModel):
    unit: str = "K"


def operations(description: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        operation
        for path in description["paths"].values()
        for method, operation in path.items()
        if method in METHODS
    ]


def references(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        reference = node.get("$ref")
        if isinstance(reference, str):
            yield reference.removeprefix(SCHEMA_PREFIX)
        for value in node.values():
            yield from references(value)
    elif isinstance(node, list):
        for value in node:
            yield from references(value)


def optional_response_fields(description: dict[str, Any]) -> set[str]:
    schemas = description["components"]["schemas"]
    waiting = [
        name for operation in operations(description) for name in references(operation["responses"])
    ]
    seen = set[str]()
    optional: set[str] = set()
    while waiting:
        name = waiting.pop()
        if name in seen:
            continue
        seen.add(name)
        schema = schemas[name]
        fields = schema.get("properties", {}).keys() - set(schema.get("required", []))
        optional |= {f"{name}.{field}" for field in fields}
        waiting.extend(references(schema))
    return optional


def test_every_response_field_is_required(app: FastAPI) -> None:
    assert optional_response_fields(app.openapi()) == set(), "Extend ResponseModel."


def test_operation_names_are_unique(app: FastAPI) -> None:
    names = [operation["operationId"] for operation in operations(app.openapi())]

    assert "get_readiness" in names
    assert len(names) == len(set(names)), f"Rename a route function: {sorted(names)}"


def test_default_is_required_in_a_response_and_optional_in_a_request() -> None:
    app = create_app()

    @app.post("/invented")
    async def save_invented(body: InventedRequest) -> InventedQuantity:
        return InventedQuantity(value=300.0, unit=body.unit)

    description = app.openapi()

    assert optional_response_fields(description) == set()
    assert "required" not in description["components"]["schemas"]["InventedRequest"]


def test_errors_of_a_route_with_input_have_one_format() -> None:
    app = create_app()

    @app.post("/invented")
    async def save_invented(body: InventedRequest) -> None: ...

    responses = app.openapi()["paths"]["/invented"]["post"]["responses"]

    assert responses.keys() == {"200", "default"}
    assert set(references(responses["default"])) == {"ErrorResponse"}


def test_finds_a_nested_response_model_without_the_setting() -> None:
    app = create_app()

    @app.get("/invented")
    async def list_invented() -> list[InventedPlainResponse]:
        return []

    assert optional_response_fields(app.openapi()) == {"InventedPlainResponse.unit"}
