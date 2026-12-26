from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.steps import DoneOn, StepKind, StepResult, StepType
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_shared_workspace,
)


async def make_signed_in_viewer(
    client: AsyncClient, session: AsyncSession
) -> tuple[Account, Workspace]:
    viewer = await make_account_with_password(session)
    owner = await make_account(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, viewer: Role.VIEWER})
    await client.post("/api/session", json={"email": viewer.email, "password": PASSWORD})
    return viewer, workspace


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


async def test_lists_the_built_in_types_and_those_of_the_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    viewer, workspace = await make_signed_in_viewer(client, session)
    # The viewer can open this one too, but its types belong there.
    other = await make_shared_workspace(session, {viewer: Role.OWNER})
    polishing = await add_type(session, workspace, "Invented polishing")
    await add_type(session, other, "Invented etching")

    answer = await client.get(f"/api/workspaces/{workspace.id}/step-types")

    assert answer.status_code == 200
    *built_in, own = answer.json()
    assert own == {
        "id": str(polishing.id),
        "code": None,
        "name": "Invented polishing",
        "kind": "preparation",
        "result": "check",
        "quantity": None,
        "unit": None,
        "done_on": "sample",
    }
    types = {step_type["code"]: step_type for step_type in built_in}
    assert None not in types
    assert types["density"] == {
        "id": types["density"]["id"],
        "code": "density",
        "name": "Density",
        "kind": "measurement",
        "result": "number",
        "quantity": "density",
        "unit": "g/cm³",
        "done_on": "pellet",
    }


async def test_lists_the_templates_with_what_each_step_waits_for(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, workspace = await make_signed_in_viewer(client, session)

    answer = await client.get(f"/api/workspaces/{workspace.id}/step-templates")

    assert answer.status_code == 200
    crystals, sintered = answer.json()
    assert (crystals["name"], crystals["is_default"]) == ("Crystals", True)
    assert (sintered["name"], sintered["is_default"]) == ("Sintered samples", False)
    assert [(item["version"], item["can_edit"]) for item in (crystals, sintered)] == [
        (1, False),
        (1, False),
    ]
    names = {step["id"]: step["name"] for step in crystals["steps"]}
    plan = [
        (
            step["name"],
            step["done_on"],
            step["is_extra"],
            [names[required] for required in step["required_step_ids"]],
        )
        for step in crystals["steps"]
    ]
    assert plan[:4] == [
        ("Weighing", "synthesis", False, []),
        ("Synthesis", "synthesis", False, ["Weighing"]),
        ("Annealing", "crystal", False, ["Synthesis"]),
        ("S & ρ", "crystal", False, ["Annealing"]),
    ]
    assert ("XRD", "synthesis", True, ["Synthesis"]) in plan
    assert ("Hall", "crystal", True, ["Annealing"]) in plan


async def test_types_and_templates_need_access_to_the_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    workspace = await make_shared_workspace(session, {await make_account(session): Role.OWNER})
    paths = [f"/api/workspaces/{workspace.id}/{name}" for name in ("step-types", "step-templates")]

    signed_out = [(await client.get(path)).status_code for path in paths]
    await make_signed_in_viewer(client, session)
    stranger = [(await client.get(path)).status_code for path in paths]

    assert (signed_out, stranger) == ([401, 401], [404, 404])
