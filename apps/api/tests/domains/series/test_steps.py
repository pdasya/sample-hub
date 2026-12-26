"""The steps that a new series starts with."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import Series
from sample_hub_api.shared.db.step_templates import StepTemplate
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import PASSWORD, make_account_with_password, make_shared_workspace

type Plan = list[tuple[str, str, list[str]]]

CRYSTALS: Plan = [
    ("Weighing", "synthesis", []),
    ("Synthesis", "synthesis", ["Weighing"]),
    ("Annealing", "crystal", ["Synthesis"]),
    ("S & ρ", "crystal", ["Annealing"]),
]
SINTERED: Plan = [
    ("Weighing", "synthesis", []),
    ("Synthesis", "synthesis", ["Weighing"]),
    ("SPS / pressing", "pellet", ["Synthesis"]),
    ("Density", "pellet", ["SPS / pressing"]),
    ("XRD", "synthesis", ["Synthesis"]),
    ("SEM / EDX", "pellet", ["SPS / pressing"]),
    ("S & ρ", "bar", ["SPS / pressing"]),
    ("Hall", "bar", ["SPS / pressing"]),
    ("Thermal (D, Cp)", "disc", ["SPS / pressing", "Density"]),
]


@pytest.fixture
async def workspace(client: AsyncClient, session: AsyncSession) -> Workspace:
    """Of the person who is signed in."""
    owner = await make_account_with_password(session)
    await client.post("/api/session", json={"email": owner.email, "password": PASSWORD})
    return await make_shared_workspace(session, {owner: Role.OWNER})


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


async def find_template(
    session: AsyncSession, workspace: Workspace, name: str | None
) -> UUID | None:
    found: UUID | None = await session.scalar(
        select(StepTemplate.id).where(
            StepTemplate.workspace_id == workspace.id, StepTemplate.name == name
        )
    )
    return found


async def create(
    client: AsyncClient,
    session: AsyncSession,
    workspace: Workspace,
    template: str | None,
    added: list[str] | None = None,
) -> Response:
    """The template by its name, the added types by their codes."""
    template_id = await find_template(session, workspace, template)
    body: dict[str, Any] = {
        "name": "Invented Series",
        "formula": None,
        "parameters": [],
        "step_template_id": str(template_id) if template_id else None,
    }
    if added is not None:
        rows = await session.execute(
            select(StepType.code, StepType.id).where(StepType.code.in_(added))
        )
        types = {code: str(type_id) for code, type_id in rows}
        body["added_step_type_ids"] = [types[code] for code in added]
    return await client.post(f"/api/workspaces/{workspace.id}/series", json=body)


def plan_of(series: dict[str, Any]) -> Plan:
    names = {step["id"]: step["name"] for step in series["steps"]}
    return [
        (step["name"], step["done_on"], [names[item] for item in step["required_step_ids"]])
        for step in series["steps"]
    ]


@pytest.mark.parametrize(
    ("template", "plan"), [("Crystals", CRYSTALS), ("Sintered samples", SINTERED), (None, [])]
)
async def test_a_new_series_gets_the_steps_of_the_template(
    client: AsyncClient,
    session: AsyncSession,
    workspace: Workspace,
    template: str | None,
    plan: Plan,
) -> None:
    created = await create(client, session, workspace, template)

    assert created.status_code == 201
    series = created.json()
    assert plan_of(series) == plan
    assert not any(step["is_optional"] or step["is_hidden"] for step in series["steps"])
    path = f"/api/workspaces/{workspace.id}/series"
    assert (await client.get(f"{path}/{series['id']}")).json() == series
    assert (await client.get(path)).json() == [series]


async def test_the_event_names_every_step_and_what_it_waits_for(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    series = (await create(client, session, workspace, "Crystals")).json()

    event = (await session.scalars(select(Event))).one()
    assert event.action == "series.created"
    steps = [change for change in event.changes if change["kind"] == "series_step"]
    assert steps == [
        {
            "kind": "series_step",
            "id": step["id"],
            "old": None,
            "new": {
                "series_id": series["id"],
                "step_type_id": step["step_type_id"],
                "name": step["name"],
                "done_on": step["done_on"],
                "position": position,
                "is_optional": False,
            },
        }
        for position, step in enumerate(series["steps"])
    ]
    requirements = [
        change["new"] for change in event.changes if change["kind"] == "step_requirement"
    ]
    assert requirements == [
        {"series_id": series["id"], "step_id": step["id"], "required_step_id": required}
        for step in series["steps"]
        for required in step["required_step_ids"]
    ]


@pytest.mark.parametrize(
    ("template", "added", "plan"),
    [
        (
            "Crystals",
            ["hall", "xrd"],
            [*CRYSTALS, ("Hall", "crystal", ["Annealing"]), ("XRD", "synthesis", ["Synthesis"])],
        ),
        # Thermal also waits for pressing, but this series has none.
        (
            "Crystals",
            ["density", "thermal"],
            [*CRYSTALS, ("Density", "pellet", []), ("Thermal (D, Cp)", "disc", ["Density"])],
        ),
        # Already in the template with XRD and Hall. This type is not among its steps.
        ("Sintered samples", ["annealing"], [*SINTERED, ("Annealing", "crystal", [])]),
        (None, ["xrd", "hall"], [("XRD", "synthesis", []), ("Hall", "crystal", [])]),
    ],
)
async def test_steps_can_be_added_to_any_set(
    client: AsyncClient,
    session: AsyncSession,
    workspace: Workspace,
    template: str | None,
    added: list[str],
    plan: Plan,
) -> None:
    created = await create(client, session, workspace, template, added)

    assert created.status_code == 201
    assert plan_of(created.json()) == plan


async def test_a_type_of_the_workspace_can_be_added(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    polishing = await add_type(session, workspace, "Invented polishing")

    created = await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={
            "name": "Invented Series",
            "formula": None,
            "parameters": [],
            "step_template_id": None,
            "added_step_type_ids": [str(polishing.id)],
        },
    )

    (step,) = created.json()["steps"]
    assert (step["step_type_id"], step["name"], step["done_on"]) == (
        str(polishing.id),
        "Invented polishing",
        "sample",
    )


async def test_wrong_added_types_are_refused_one_by_one(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    person = await make_account_with_password(session)
    foreign = await add_type(
        session, await make_shared_workspace(session, {person: Role.OWNER}), "Invented etching"
    )
    same_name = await add_type(session, workspace, "hall")
    types = {
        code: type_id for code, type_id in await session.execute(select(StepType.code, StepType.id))
    }
    template_id = await find_template(session, workspace, "Crystals")

    refused = await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={
            "name": "Invented Series",
            "formula": None,
            "parameters": [],
            "step_template_id": str(template_id),
            "added_step_type_ids": [
                str(type_id)
                for type_id in (
                    types["hall"],
                    foreign.id,
                    types["annealing"],
                    same_name.id,
                    uuid4(),
                )
            ],
        },
    )

    assert refused.status_code == 422
    assert [(item["location"], item["code"]) for item in refused.json()["details"]] == [
        (["body", "added_step_type_ids", 1], "unknown_step_type"),
        (["body", "added_step_type_ids", 2], "repeated_step"),
        (["body", "added_step_type_ids", 3], "repeated_step"),
        (["body", "added_step_type_ids", 4], "unknown_step_type"),
    ]
    assert (await session.scalars(select(Series))).all() == []
    assert (await session.scalars(select(Event))).all() == []


async def test_an_unknown_template_is_refused(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    person = await make_account_with_password(session)
    other = await make_shared_workspace(session, {person: Role.OWNER})
    ready = await session.scalar(select(StepTemplate.id).where(StepTemplate.code == "crystals"))
    for template_id in (uuid4(), await find_template(session, other, "Crystals"), ready):
        await refuse_template(client, session, workspace, template_id)


async def refuse_template(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, template_id: UUID | None
) -> None:
    refused = await client.post(
        f"/api/workspaces/{workspace.id}/series",
        json={
            "name": "Invented Series",
            "formula": None,
            "parameters": [],
            "step_template_id": str(template_id),
        },
    )

    assert refused.status_code == 422
    (detail,) = refused.json()["details"]
    assert (detail["location"], detail["code"]) == (
        ["body", "step_template_id"],
        "unknown_step_template",
    )
    assert (await session.scalars(select(Series))).all() == []
