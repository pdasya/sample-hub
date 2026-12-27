"""The steps that a new series starts with."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.series.schemas import NewSeries
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import Series
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import PASSWORD, make_account_with_password, make_shared_workspace

type Json = dict[str, Any]


@pytest.fixture
async def workspace(client: AsyncClient, session: AsyncSession) -> Workspace:
    """Of the person who is signed in."""
    owner = await make_account_with_password(session)
    await client.post("/api/session", json={"email": owner.email, "password": PASSWORD})
    return await make_shared_workspace(session, {owner: Role.OWNER})


@pytest.fixture
async def steps(session: AsyncSession) -> list[Json]:
    """Two of the same type, and one that waits for a step in a later column."""
    rows = await session.execute(
        select(StepType.code, StepType.id).where(StepType.code.is_not(None))
    )
    types = {code: str(type_id) for code, type_id in rows}
    return [
        step(types["synthesis"], "Synthesis", done_on="synthesis"),
        step(types["hall"], "Hall", 3, is_optional=True),
        step(types["annealing"], "Annealing", 0),
        step(types["annealing"], "Second annealing", 0, 2),
    ]


def step(type_id: str, name: str, *required: int, **values: Any) -> Json:
    return {
        "step_type_id": type_id,
        "name": name,
        "done_on": "crystal",
        "is_optional": False,
        "required_steps": list(required),
        **values,
    }


async def add_type(session: AsyncSession, workspace: Workspace, name: str) -> StepType:
    step_type = StepType(
        workspace_id=workspace.id,
        name=name,
        kind=StepKind.PREPARATION,
        result=StepResult.CHECK,
        done_on=DoneOn.SAMPLE,
    )
    session.add(step_type)
    await session.flush()
    return step_type


async def create(client: AsyncClient, workspace: Workspace, steps: list[Json]) -> Response:
    return await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={"name": "Invented Series", "formula": None, "parameters": [], "steps": steps},
    )


def as_sent(series: Json) -> list[Json]:
    places = {item["id"]: place for place, item in enumerate(series["steps"])}
    return [
        {
            **{key: item[key] for key in ("step_type_id", "name", "done_on", "is_optional")},
            "required_steps": sorted(places[required] for required in item["required_step_ids"]),
        }
        for item in series["steps"]
    ]


async def test_a_new_series_gets_the_steps_as_they_were_sent(
    client: AsyncClient, workspace: Workspace, steps: list[Json]
) -> None:
    created = await create(client, workspace, steps)

    assert created.status_code == 201
    series = created.json()
    assert as_sent(series) == steps
    assert not any(item["is_hidden"] for item in series["steps"])
    path = f"/api/workspaces/{workspace.id}/series"
    assert (await client.get(f"{path}/{series['id']}")).json() == series
    assert (await client.get(path)).json() == [series]


async def test_another_order_changes_neither_requirements_nor_optional_steps(
    client: AsyncClient, workspace: Workspace, steps: list[Json]
) -> None:
    def plan_of(series: Json) -> dict[str, tuple[bool, set[str]]]:
        names = {item["id"]: item["name"] for item in series["steps"]}
        return {
            item["name"]: (item["is_optional"], {names[id_] for id_ in item["required_step_ids"]})
            for item in series["steps"]
        }

    backwards = [
        {**item, "required_steps": [3 - place for place in item["required_steps"]]}
        for item in reversed(steps)
    ]

    first = (await create(client, workspace, steps)).json()
    second = (await create(client, workspace, backwards)).json()

    assert [item["name"] for item in second["steps"]] == [item["name"] for item in reversed(steps)]
    assert plan_of(first) == plan_of(second)


async def test_a_series_can_start_without_steps(client: AsyncClient, workspace: Workspace) -> None:
    created = await create(client, workspace, [])

    assert (created.status_code, created.json()["steps"]) == (201, [])


async def test_the_event_names_every_step_and_what_it_waits_for(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, steps: list[Json]
) -> None:
    series = (await create(client, workspace, steps)).json()

    event = (await session.scalars(select(Event))).one()
    assert event.action == "series.created"
    assert [change for change in event.changes if change["kind"] == "series_step"] == [
        {
            "kind": "series_step",
            "id": item["id"],
            "old": None,
            "new": {
                "series_id": series["id"],
                "step_type_id": item["step_type_id"],
                "name": item["name"],
                "done_on": item["done_on"],
                "position": position,
                "is_optional": item["is_optional"],
            },
        }
        for position, item in enumerate(series["steps"])
    ]
    assert [change["new"] for change in event.changes if change["kind"] == "step_requirement"] == [
        {"series_id": series["id"], "step_id": item["id"], "required_step_id": required}
        for item in series["steps"]
        for required in item["required_step_ids"]
    ]


async def test_a_type_of_the_workspace_can_be_used(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    polishing = await add_type(session, workspace, "Invented polishing")
    steps = [step(str(polishing.id), "Invented polishing", done_on="sample")]

    created = await create(client, workspace, steps)

    assert as_sent(created.json()) == steps


async def assert_nothing_saved(session: AsyncSession) -> None:
    assert (await session.scalars(select(Series))).all() == []
    assert (await session.scalars(select(Event))).all() == []


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda steps: steps[0].update(required_steps=[4]), "unknown_step"),
        (lambda steps: steps[0].update(required_steps=[0]), "circular_steps"),
        (lambda steps: steps[0].update(required_steps=[3]), "circular_steps"),
        (lambda steps: steps.extend([steps[0]] * 47), "too_long"),
    ],
)
async def test_an_impossible_plan_is_refused(
    client: AsyncClient,
    session: AsyncSession,
    workspace: Workspace,
    steps: list[Json],
    change: Callable[[list[Json]], None],
    code: str,
) -> None:
    change(steps)

    refused = await create(client, workspace, steps)

    assert refused.status_code == 422
    (detail,) = refused.json()["details"]
    assert (detail["location"], detail["code"]) == (["body", "steps"], code)
    await assert_nothing_saved(session)


async def test_a_long_list_is_refused_before_its_order_is_checked(steps: list[Json]) -> None:
    circle = [{**steps[0], "required_steps": [(place + 1) % 51]} for place in range(51)]

    with pytest.raises(ValidationError) as refused:
        NewSeries.model_validate(
            {"name": "Invented Series", "formula": None, "parameters": [], "steps": circle}
        )

    assert [error["type"] for error in refused.value.errors()] == ["too_long"]


async def test_repeated_names_are_refused_one_by_one(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, steps: list[Json]
) -> None:
    steps[1]["name"] = "synthesis"
    steps[3]["name"] = " ANNEALING "

    refused = await create(client, workspace, steps)

    assert refused.status_code == 422
    assert [(item["location"], item["code"]) for item in refused.json()["details"]] == [
        (["body", "steps", 1, "name"], "repeated_step"),
        (["body", "steps", 3, "name"], "repeated_step"),
    ]
    await assert_nothing_saved(session)


async def test_unknown_types_and_those_of_another_workspace_are_refused(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, steps: list[Json]
) -> None:
    person = await make_account_with_password(session)
    other = await make_shared_workspace(session, {person: Role.OWNER})
    foreign = await add_type(session, other, "Invented etching")
    steps[1]["step_type_id"] = str(foreign.id)
    steps[2]["step_type_id"] = str(uuid4())

    refused = await create(client, workspace, steps)

    assert refused.status_code == 422
    assert [(item["location"], item["code"]) for item in refused.json()["details"]] == [
        (["body", "steps", 1, "step_type_id"], "unknown_step_type"),
        (["body", "steps", 2, "step_type_id"], "unknown_step_type"),
    ]
    await assert_nothing_saved(session)
