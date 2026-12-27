"""Creating a series together with its samples, and finding IDs that are taken. All values are
invented.
"""

from typing import Any

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import GroupAccess
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_sample,
    make_series,
    make_shared_workspace,
)


async def sign_in(client: AsyncClient, account: Account) -> None:
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


async def open_workspace(
    client: AsyncClient, session: AsyncSession, role: Role = Role.EDITOR
) -> tuple[Account, Workspace]:
    """A colleague who owns the workspace, in which a person with `role` is signed in."""
    colleague = await make_account(session)
    person = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {colleague: Role.OWNER, person: role})
    await sign_in(client, person)
    return colleague, workspace


async def send(client: AsyncClient, workspace: Workspace, **samples: Any) -> Response:
    body = {
        "name": "Invented",
        "formula": None,
        "parameters": [
            {"name": "x", "quantity": "number", "unit": "1"},
            {"name": "T_ann", "quantity": "temperature", "unit": "°C"},
        ],
        "steps": [],
        "samples": {"label_pattern": "INV-###", "parameters": [], **samples},
    }
    return await client.post(f"/api/workspaces/{workspace.id}/series", json=body)


def grid(parameter: int, *values: str) -> dict[str, Any]:
    return {"parameter": parameter, "values": list(values)}


async def test_a_series_is_created_with_its_samples(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, workspace = await open_workspace(client, session)

    created = await send(
        client,
        workspace,
        first_number=7,
        # In another order than the parameters of the series.
        parameters=[grid(1, "600", "650"), grid(0, "0.00", "0.10")],
        left_out=[[0, 1]],
    )

    assert created.status_code == 201, created.json()
    x, t_ann = (parameter["id"] for parameter in created.json()["parameters"])
    path = f"/api/workspaces/{workspace.id}/series/{created.json()['id']}/matrix"
    samples = (await client.get(path)).json()["samples"]
    assert [
        (sample["label"], {value["parameter_id"]: value["value"] for value in sample["values"]})
        for sample in samples
    ] == [
        ("INV-007", {t_ann: "600", x: "0.00"}),
        ("INV-008", {t_ann: "650", x: "0.00"}),
        ("INV-009", {t_ann: "650", x: "0.10"}),
    ]
    events = (await session.scalars(select(Event).order_by(Event.id))).all()
    assert [event.action for event in events] == ["series.created", "sample.created"]
    assert [str(sample_id) for sample_id in events[1].sample_ids] == [
        sample["id"] for sample in samples
    ]


async def test_the_answer_names_the_ids_that_are_taken(
    client: AsyncClient, session: AsyncSession
) -> None:
    colleague, workspace = await open_workspace(client, session)
    await make_sample(session, await make_series(session, workspace, colleague), label="inv-002")

    refused = await send(client, workspace, parameters=[grid(0, "1", "2")])

    assert (refused.status_code, refused.json()["code"]) == (409, "labels_taken")
    (detail,) = refused.json()["details"]
    assert (detail["location"], detail["label"]) == (
        ["body", "samples", "label_pattern"],
        "INV-002",
    )


@pytest.mark.parametrize(
    ("samples", "location", "problem"),
    [
        ({"parameters": [grid(2, "1")]}, [], "unknown_parameter"),
        ({"parameters": [grid(-1, "1")]}, ["parameters", 0, "parameter"], "greater_than_equal"),
        ({"parameters": [grid(0, "1"), grid(0, "2")]}, ["parameters"], "repeated_parameter"),
        ({"parameters": [grid(0, "1")], "left_out": [[0]]}, ["left_out"], "no_samples"),
        (
            {"parameters": [grid(1, "1"), grid(0, "1", "1e400")]},
            ["parameters", 1, "values", 1],
            "value_out_of_range",
        ),
    ],
)
async def test_says_what_is_wrong_in_the_samples(
    client: AsyncClient,
    session: AsyncSession,
    samples: dict[str, Any],
    location: list[str | int],
    problem: str,
) -> None:
    _, workspace = await open_workspace(client, session)

    refused = await send(client, workspace, **samples)

    assert refused.status_code == 422
    assert [(detail["location"], detail["code"]) for detail in refused.json()["details"]] == [
        (["body", "samples", *location], problem)
    ]


async def list_taken(client: AsyncClient, workspace: Workspace, **values: Any) -> Response:
    return await client.get(
        f"/api/workspaces/{workspace.id}/taken-sample-labels",
        params={"label_pattern": "INV-###", "count": 3, **values},
    )


async def test_taken_ids_are_found_in_the_whole_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    colleague, workspace = await open_workspace(client, session)
    closed = await make_series(session, workspace, colleague, group_access=GroupAccess.NONE)
    for label in ("INV-004", "inv-002", "INV-001", "OTHER-003"):
        await make_sample(session, closed, label=label)
    elsewhere = await make_shared_workspace(session, {colleague: Role.OWNER})
    await make_sample(session, await make_series(session, elsewhere, colleague), label="INV-003")

    assert (await list_taken(client, workspace)).json() == ["INV-001", "INV-002"]
    assert (await list_taken(client, workspace, first_number=3)).json() == ["INV-004"]
    assert (await list_taken(client, workspace, first_number=5)).json() == []


async def test_a_pattern_without_a_number_is_refused(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, workspace = await open_workspace(client, session)

    refused = await list_taken(client, workspace, label_pattern="INV")

    assert refused.status_code == 422
    (detail,) = refused.json()["details"]
    assert (detail["location"], detail["code"]) == (["query", "label_pattern"], "label_number")


async def test_only_who_may_add_samples_finds_taken_ids(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account(session)
    foreign = await make_shared_workspace(session, {owner: Role.OWNER})
    assert (await list_taken(client, foreign)).status_code == 401
    _, workspace = await open_workspace(client, session, Role.VIEWER)

    assert (await list_taken(client, workspace)).status_code == 403
    assert (await list_taken(client, foreign)).status_code == 404
