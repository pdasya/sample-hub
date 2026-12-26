"""Rules that keep the generated web types exact and stable."""

from collections.abc import Iterable, Iterator
from decimal import Decimal
from typing import Any, get_args

from fastapi import FastAPI
from pydantic import BaseModel, computed_field

from sample_hub_api.app.main import create_app
from sample_hub_api.shared.schemas import ResponseModel

METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
SCHEMA_PREFIX = "#/components/schemas/"
# Units that a field can have in its name. Add one with the first field that needs it.
UNIT_SUFFIXES = ("_k",)


class InventedQuantity(ResponseModel):
    value: float
    unit: str = "K"


class InventedNumbers(ResponseModel):
    temperature_k: float
    value: float
    entered: Decimal
    spread: list[float] | None
    version: int


class InventedTwoNumbers(ResponseModel):
    value: float
    value_si: float
    unit: str
    mass: Decimal
    mass_unit: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ratio(self) -> float:
        return self.value / self.value_si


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


def _holds_a_number(annotation: Any) -> bool:
    """Also inside a list or an optional field. A whole number is a count or a version."""
    return annotation in (float, Decimal) or any(map(_holds_a_number, get_args(annotation)))


def response_models(model: type[ResponseModel] = ResponseModel) -> Iterator[type[ResponseModel]]:
    for child in model.__subclasses__():
        yield child
        yield from response_models(child)


def numbers_without_a_unit(models: Iterable[type[ResponseModel]]) -> set[str]:
    # Not from the description: a Decimal is an ordinary string there.
    missing = set[str]()
    for model in models:
        types = {name: field.annotation for name, field in model.model_fields.items()}
        types |= {name: field.return_type for name, field in model.model_computed_fields.items()}
        without = {
            name
            for name, type_ in types.items()
            if _holds_a_number(type_)
            and not name.endswith(UNIT_SUFFIXES)
            and f"{name}_unit" not in types
        }
        # A field `unit` can mean only one of them.
        if "unit" not in types or len(without) > 1:
            missing |= {f"{model.__name__}.{name}" for name in without}
    return missing


def test_every_response_field_is_required(app: FastAPI) -> None:
    assert optional_response_fields(app.openapi()) == set(), "Extend ResponseModel."


def test_every_number_in_a_response_has_its_unit() -> None:
    ours = [model for model in response_models() if model.__module__.startswith("sample_hub_api.")]

    assert ours
    assert numbers_without_a_unit(ours) == set(), (
        "Name the unit in the field, or add a field `unit`, or `<name>_unit` if there are several."
    )


def test_finds_a_number_without_a_unit() -> None:
    assert numbers_without_a_unit([InventedNumbers, InventedQuantity, InventedTwoNumbers]) == {
        "InventedNumbers.value",
        "InventedNumbers.entered",
        "InventedNumbers.spread",
        "InventedTwoNumbers.value",
        "InventedTwoNumbers.value_si",
        "InventedTwoNumbers.ratio",
    }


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
