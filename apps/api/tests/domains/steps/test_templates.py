"""Creating, changing and deleting the step templates of a workspace."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.step_templates import StepTemplate
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_member,
    make_shared_workspace,
)

type Json = dict[str, Any]


@pytest.fixture
async def workspace(client: AsyncClient, session: AsyncSession) -> Workspace:
    """An Editor of it is signed in."""
    editor = await make_account_with_password(session)
    await client.post("/api/session", json={"email": editor.email, "password": PASSWORD})
    return await make_shared_workspace(
        session, {await make_account(session): Role.OWNER, editor: Role.EDITOR}
    )


@pytest.fixture
async def types(session: AsyncSession) -> dict[str, str]:
    """The ids of the built-in step types by their codes."""
    rows = await session.execute(select(StepType.code, StepType.id))
    return {code: str(type_id) for code, type_id in rows if code}


def path_of(workspace: Workspace, template: Json | None = None) -> str:
    path = f"/api/workspaces/{workspace.id}/step-templates"
    return f"{path}/{template['id']}" if template else path


def step(type_id: str, name: str, *required: int, **values: Any) -> Json:
    return {
        "step_type_id": type_id,
        "name": name,
        "done_on": "crystal",
        "is_optional": False,
        "is_extra": False,
        "required_steps": list(required),
        **values,
    }


@pytest.fixture
def body(types: dict[str, str]) -> Json:
    """Two annealings, which no ready template has."""
    return {
        "name": "Invented plan",
        "is_default": False,
        "steps": [
            step(types["synthesis"], "Synthesis", done_on="synthesis"),
            step(types["hall"], "Hall", 2, is_optional=True),
            step(types["annealing"], "Annealing", 0),
            step(types["annealing"], "Second annealing", 2, 0),
            step(types["xrd"], "XRD", 0, is_extra=True, done_on="synthesis"),
        ],
    }


def as_sent(template: Json) -> Json:
    """The body that would create the same template."""
    places = {item["id"]: place for place, item in enumerate(template["steps"])}
    return {
        "name": template["name"],
        "is_default": template["is_default"],
        "steps": [
            {
                **{name: value for name, value in item.items() if name in step("", "")},
                "required_steps": sorted(places[id_] for id_ in item["required_step_ids"]),
            }
            for item in template["steps"]
        ],
    }


def sorted_steps(body: Json) -> Json:
    steps = [{**item, "required_steps": sorted(item["required_steps"])} for item in body["steps"]]
    return {**body, "steps": steps}


async def list_templates(client: AsyncClient, workspace: Workspace) -> list[Json]:
    templates: list[Json] = (await client.get(path_of(workspace))).json()
    return templates


async def events_of(session: AsyncSession) -> list[tuple[str, list[Json]]]:
    events = await session.scalars(select(Event).order_by(Event.id))
    return [(event.action, event.changes) for event in events]


async def test_creates_a_template(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    created = await client.post(path_of(workspace), json=body)

    assert created.status_code == 201
    template = created.json()
    assert as_sent(template) == sorted_steps(body)
    assert (template["version"], template["can_edit"]) == (1, True)
    assert (await list_templates(client, workspace))[2:] == [template]
    assert await events_of(session) == [
        (
            "step_template.created",
            [
                {
                    "kind": "step_template",
                    "id": template["id"],
                    "old": None,
                    "new": {"workspace_id": str(workspace.id), **sorted_steps(body)},
                }
            ],
        )
    ]


async def test_a_ready_template_can_be_copied_changed_and_deleted(
    client: AsyncClient, session: AsyncSession, workspace: Workspace
) -> None:
    crystals, sintered = await list_templates(client, workspace)

    copied = await client.post(
        path_of(workspace), json={**as_sent(crystals), "name": "Copy", "is_default": False}
    )
    changed = await client.put(
        path_of(workspace, crystals),
        json={**as_sent(crystals), "name": "Our crystals", "version": 1},
    )
    deleted = await client.delete(path_of(workspace, sintered), params={"version": 1})

    assert as_sent(copied.json())["steps"] == as_sent(crystals)["steps"]
    # Only the name has changed, so the steps are the same rows.
    assert changed.json() == {**crystals, "name": "Our crystals", "version": 2}
    assert deleted.status_code == 204
    assert await list_templates(client, workspace) == [changed.json(), copied.json()]
    _, renamed, removed = await events_of(session)
    assert renamed == (
        "step_template.changed",
        [
            {
                "kind": "step_template",
                "id": crystals["id"],
                "old": {"name": "Crystals"},
                "new": {"name": "Our crystals"},
            }
        ],
    )
    assert removed == (
        "step_template.deleted",
        [
            {
                "kind": "step_template",
                "id": sintered["id"],
                "old": {"workspace_id": str(workspace.id), **as_sent(sintered)},
                "new": None,
            }
        ],
    )
    # Another workspace still starts with the ready ones.
    other = await make_shared_workspace(session, {await make_account(session): Role.OWNER})
    names = await session.scalars(
        select(StepTemplate.name)
        .where(StepTemplate.workspace_id == other.id)
        .order_by(StepTemplate.id)
    )
    assert names.all() == ["Crystals", "Sintered samples"]


async def test_changing_or_deleting_a_template_does_not_reach_its_series(
    client: AsyncClient, workspace: Workspace, body: Json
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()
    series_path = f"/api/workspaces/{workspace.id}/series"
    series = (
        await client.post(
            series_path,
            json={
                "name": "Invented Series",
                "formula": None,
                "parameters": [],
                "step_template_id": template["id"],
            },
        )
    ).json()
    names = {item["id"]: item["name"] for item in series["steps"]}
    assert [
        (item["name"], item["is_optional"], {names[id_] for id_ in item["required_step_ids"]})
        for item in series["steps"]
    ] == [
        ("Synthesis", False, set()),
        ("Hall", True, {"Annealing"}),
        ("Annealing", False, {"Synthesis"}),
        ("Second annealing", False, {"Annealing", "Synthesis"}),
    ]

    steps = [body["steps"][0]]
    changed = await client.put(
        path_of(workspace, template), json={**body, "steps": steps, "version": 1}
    )
    after_change = (await client.get(f"{series_path}/{series['id']}")).json()
    await client.delete(path_of(workspace, template), params={"version": 2})
    after_deletion = (await client.get(f"{series_path}/{series['id']}")).json()

    assert (changed.json()["version"], as_sent(changed.json())["steps"]) == (2, steps)
    assert after_change == after_deletion == series


async def test_the_event_of_a_change_has_the_old_and_the_new_steps(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()
    steps = [{**body["steps"][2], "required_steps": []}, *body["steps"][:2]]
    steps[2] = {**steps[2], "required_steps": [0]}

    changed = await client.put(
        path_of(workspace, template), json={**body, "steps": steps, "version": 1}
    )
    same = await client.put(
        path_of(workspace, template), json={**body, "steps": steps, "version": 2}
    )

    assert [item["name"] for item in changed.json()["steps"]] == ["Annealing", "Synthesis", "Hall"]
    assert same.json() == changed.json()
    _, (action, changes) = await events_of(session)
    assert action == "step_template.changed"
    assert changes == [
        {
            "kind": "step_template",
            "id": template["id"],
            "old": {"steps": sorted_steps(body)["steps"]},
            "new": {"steps": steps},
        }
    ]


async def test_a_new_default_replaces_the_old_one(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    crystals, sintered = await list_templates(client, workspace)

    await client.post(path_of(workspace), json={**body, "is_default": True})
    assert [item["is_default"] for item in await list_templates(client, workspace)] == [
        False,
        False,
        True,
    ]
    await client.put(
        path_of(workspace, sintered),
        json={**as_sent(sintered), "is_default": True, "version": 1},
    )

    templates = await list_templates(client, workspace)
    assert [(item["is_default"], item["version"]) for item in templates] == [
        (False, 2),
        (True, 2),
        (False, 2),
    ]
    (_, first), (_, second) = await events_of(session)
    no_longer = {"old": {"is_default": True}, "new": {"is_default": False}}
    kind = {"kind": "step_template"}
    assert first[1:] == [{**kind, "id": crystals["id"], **no_longer}]
    assert second[1:] == [{**kind, "id": templates[2]["id"], **no_longer}]


async def test_a_workspace_can_be_without_a_default(
    client: AsyncClient, workspace: Workspace
) -> None:
    crystals, _ = await list_templates(client, workspace)

    changed = await client.put(
        path_of(workspace, crystals),
        json={**as_sent(crystals), "is_default": False, "version": 1},
    )

    assert changed.status_code == 200
    assert not any(item["is_default"] for item in await list_templates(client, workspace))


async def test_an_outdated_change_is_refused(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()
    path = path_of(workspace, template)
    current = (await client.put(path, json={**body, "name": "Second", "version": 1})).json()

    refused = [
        await client.put(path, json={**body, "name": "Third", "version": 1}),
        await client.delete(path, params={"version": 1}),
    ]

    assert [(item.status_code, item.json()["code"]) for item in refused] == [
        (409, "edit_conflict")
    ] * 2
    assert (await list_templates(client, workspace))[2] == current
    assert len(await events_of(session)) == 2


async def test_a_taken_name_is_refused(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()

    refused = [
        await client.post(path_of(workspace), json={**body, "name": "crystals"}),
        await client.put(
            path_of(workspace, template), json={**body, "name": "CRYSTALS", "version": 1}
        ),
    ]

    assert [(item.status_code, item.json()["code"]) for item in refused] == [
        (409, "name_taken")
    ] * 2
    assert len(await events_of(session)) == 1


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda steps: steps[0].update(required_steps=[3]), "circular_steps"),
        (lambda steps: steps[0].update(required_steps=[0]), "circular_steps"),
        (lambda steps: steps[0].update(required_steps=[5]), "unknown_step"),
        (lambda steps: steps[0].update(required_steps=[4]), "waits_for_extra_step"),
        (
            lambda steps: steps.append({**steps[4], "name": "Second XRD"}),
            "repeated_extra_step",
        ),
        (lambda steps: steps.clear(), "too_short"),
        (lambda steps: steps.extend([steps[0]] * 46), "too_long"),
    ],
)
async def test_an_impossible_plan_is_refused(
    client: AsyncClient,
    session: AsyncSession,
    workspace: Workspace,
    body: Json,
    change: Callable[[list[Json]], None],
    code: str,
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()
    change(body["steps"])

    refused = [
        await client.post(path_of(workspace), json={**body, "name": "Another"}),
        await client.put(path_of(workspace, template), json={**body, "version": 1}),
    ]

    for answer in refused:
        assert answer.status_code == 422
        (detail,) = answer.json()["details"]
        assert (detail["location"], detail["code"]) == (["body", "steps"], code)
    assert len(await events_of(session)) == 1


async def test_wrong_steps_are_refused_one_by_one(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    stranger = await make_account(session)
    foreign = StepType(
        workspace_id=(await make_shared_workspace(session, {stranger: Role.OWNER})).id,
        name="Invented etching",
        kind=StepKind.PREPARATION,
        result=StepResult.CHECK,
        done_on=DoneOn.SAMPLE,
    )
    session.add(foreign)
    await session.flush()

    async def problems() -> list[tuple[list[str | int], str]]:
        answer = await client.post(path_of(workspace), json=body)
        assert answer.status_code == 422
        return [(item["location"], item["code"]) for item in answer.json()["details"]]

    body["steps"][1]["name"] = "SYNTHESIS"
    body["steps"][3]["name"] = "annealing"
    assert await problems() == [
        (["body", "steps", 1, "name"], "repeated_step"),
        (["body", "steps", 3, "name"], "repeated_step"),
    ]
    body["steps"][0]["step_type_id"] = str(foreign.id)
    body["steps"][2]["step_type_id"] = str(uuid4())
    assert await problems() == [
        (["body", "steps", 0, "step_type_id"], "unknown_step_type"),
        (["body", "steps", 2, "step_type_id"], "unknown_step_type"),
    ]
    assert await events_of(session) == []


async def test_a_type_of_the_workspace_can_be_used(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    own = StepType(
        workspace_id=workspace.id,
        name="Invented polishing",
        kind=StepKind.PREPARATION,
        result=StepResult.CHECK,
        done_on=DoneOn.SAMPLE,
    )
    session.add(own)
    await session.flush()
    body["steps"] = [step(str(own.id), "Polishing", done_on="sample")]

    created = await client.post(path_of(workspace), json=body)

    assert created.status_code == 201
    assert as_sent(created.json()) == body


async def send_changes(
    client: AsyncClient, workspace: Workspace, template: Json, body: Json
) -> list[Response]:
    path = path_of(workspace, template)
    return [
        await client.post(path_of(workspace), json={**body, "name": "Another"}),
        await client.put(path, json={**body, "name": "Changed", "version": 1}),
        await client.delete(path, params={"version": 1}),
    ]


async def test_only_owners_and_editors_change_templates(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    template = (await client.post(path_of(workspace), json=body)).json()
    await client.delete("/api/session")
    signed_out = await send_changes(client, workspace, template, body)
    person = await make_account_with_password(session)
    await client.post("/api/session", json={"email": person.email, "password": PASSWORD})
    stranger = await send_changes(client, workspace, template, body)
    await make_member(session, workspace, person, Role.VIEWER)
    viewer = await send_changes(client, workspace, template, body)

    assert [answer.status_code for answer in (*signed_out, *stranger, *viewer)] == [
        *[401] * 3,
        *[404] * 3,
        *[403] * 3,
    ]
    assert (await list_templates(client, workspace))[2] == {**template, "can_edit": False}


async def test_a_template_of_another_workspace_is_not_found(
    client: AsyncClient, session: AsyncSession, workspace: Workspace, body: Json
) -> None:
    owner = await make_account(session)
    other = await make_shared_workspace(session, {owner: Role.OWNER})
    rows = await session.scalars(
        select(StepTemplate.id).where(
            (StepTemplate.workspace_id == other.id) | StepTemplate.workspace_id.is_(None)
        )
    )

    for template_id in rows.all():
        path = f"{path_of(workspace)}/{template_id}"
        changed = await client.put(path, json={**body, "version": 1})
        deleted = await client.delete(path, params={"version": 1})
        assert (changed.status_code, deleted.status_code) == (404, 404)
    assert await events_of(session) == []
