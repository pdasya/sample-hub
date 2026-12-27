from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_personal_workspace,
    make_shared_workspace,
)


async def test_only_the_owner_sees_a_personal_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    own = await make_personal_workspace(session, person)
    of_another = await make_personal_workspace(session, await make_account(session))
    # Nobody belongs to it.
    shared = Workspace(name="Invented Group")
    session.add(shared)
    await session.flush()
    await client.post("/api/session", json={"email": person.email, "password": PASSWORD})

    listed = await client.get("/api/workspaces")
    refused = [
        await client.get(f"/api/workspaces/{workspace_id}")
        for workspace_id in (of_another.id, shared.id, uuid4())
    ]

    assert listed.json() == [
        {
            "id": str(own.id),
            "is_personal": True,
            "name": None,
            "version": 1,
            "role": "owner",
            "can_edit": True,
            "can_manage": False,
        }
    ]
    assert {answer.status_code for answer in refused} == {404}
    assert refused[0].json() == refused[1].json() == refused[2].json()
    assert refused[0].json()["code"] == "not_found"


@pytest.mark.parametrize("is_known", [True, False])
async def test_nobody_sees_a_workspace_without_signing_in(
    client: AsyncClient, session: AsyncSession, is_known: bool
) -> None:
    workspace = await make_personal_workspace(session, await make_account(session))
    workspace_id = workspace.id if is_known else uuid4()

    for path in ("/api/workspaces", f"/api/workspaces/{workspace_id}"):
        response = await client.get(path)
        assert (response.status_code, response.json()["code"]) == (401, "not_signed_in")


async def test_whoever_creates_a_workspace_is_its_owner_and_only_member(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    other = await make_account(session)
    await make_shared_workspace(session, {other: Role.OWNER, person: Role.VIEWER})
    await client.post("/api/session", json={"email": person.email, "password": PASSWORD})

    # Two workspaces can have the same name.
    created = [
        await client.post("/api/workspaces", json={"name": " Invented Group "}) for _ in range(2)
    ]

    assert [answer.status_code for answer in created] == [201, 201]
    first = created[0].json()
    assert first == {
        "id": first["id"],
        "is_personal": False,
        "name": "Invented Group",
        "version": 1,
        "role": "owner",
        "can_edit": True,
        "can_manage": True,
    }
    listed = (await client.get("/api/workspaces")).json()
    assert [workspace["role"] for workspace in listed] == ["viewer", "owner", "owner"]
    assert [workspace["can_manage"] for workspace in listed] == [False, True, True]
    member = (
        await session.scalars(
            select(WorkspaceMember).where(WorkspaceMember.workspace_id == first["id"])
        )
    ).one()
    assert (member.account_id, member.role) == (person.id, "owner")
    event = (await session.scalars(select(Event).order_by(Event.id))).all()[0]
    assert (event.actor_id, event.action) == (person.id, "workspace.created")
    *changes, crystals, sintered = event.changes
    templates = (await client.get(f"/api/workspaces/{first['id']}/step-templates")).json()
    assert [crystals, sintered] == [
        {
            "kind": "step_template",
            "id": template["id"],
            "old": None,
            "new": {
                "workspace_id": first["id"],
                "name": template["name"],
                "is_default": template["is_default"],
            },
        }
        for template in templates
    ]
    assert changes == [
        {"kind": "workspace", "id": first["id"], "old": None, "new": {"name": "Invented Group"}},
        {
            "kind": "workspace_member",
            "id": str(member.id),
            "old": None,
            "new": {"workspace_id": first["id"], "account_id": str(person.id), "role": "owner"},
        },
    ]


async def test_owner_renames_a_workspace(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    old = workspace.name
    await client.post("/api/session", json={"email": owner.email, "password": PASSWORD})

    answers = [
        await client.patch(
            f"/api/workspaces/{workspace.id}", json={"name": "Invented Lab", "version": version}
        )
        for version in (1, 2)
    ]
    outdated = await client.patch(
        f"/api/workspaces/{workspace.id}", json={"name": "Invented Office", "version": 1}
    )

    assert [(answer.json()["name"], answer.json()["version"]) for answer in answers] == [
        ("Invented Lab", 2)
    ] * 2
    assert (outdated.status_code, outdated.json()["code"]) == (409, "edit_conflict")
    await session.refresh(workspace)
    assert workspace.name == "Invented Lab"
    (event,) = await session.scalars(select(Event))  # none for the name it already had
    assert (event.actor_id, event.action) == (owner.id, "workspace.renamed")
    assert event.changes == [
        {
            "kind": "workspace",
            "id": str(workspace.id),
            "old": {"name": old},
            "new": {"name": "Invented Lab"},
        }
    ]


async def test_refuses_to_rename(client: AsyncClient, session: AsyncSession) -> None:
    person = await make_account_with_password(session)
    other = await make_account(session)
    personal = await make_personal_workspace(session, person)
    as_editor = await make_shared_workspace(session, {other: Role.OWNER, person: Role.EDITOR})
    foreign = await make_shared_workspace(session, {other: Role.OWNER})
    names = [workspace.name for workspace in (personal, as_editor, foreign)]

    async def rename(workspace: Workspace) -> tuple[int, str]:
        answer = await client.patch(
            f"/api/workspaces/{workspace.id}", json={"name": "New", "version": 1}
        )
        return answer.status_code, answer.json()["code"]

    signed_out = await rename(as_editor)
    await client.post("/api/session", json={"email": person.email, "password": PASSWORD})

    assert signed_out == (401, "not_signed_in")
    assert await rename(personal) == (403, "forbidden")
    assert await rename(as_editor) == (403, "forbidden")
    assert await rename(foreign) == (404, "not_found")
    for workspace in (personal, as_editor, foreign):
        await session.refresh(workspace)
    assert [workspace.name for workspace in (personal, as_editor, foreign)] == names
    assert (await session.scalars(select(Event))).all() == []


async def test_refuses_a_wrong_name(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    signed_out = await client.post("/api/workspaces", json={"name": "Invented Group"})
    await client.post("/api/session", json={"email": owner.email, "password": PASSWORD})

    assert signed_out.status_code == 401
    for body in (
        {},
        {"name": " "},
        {"name": "a\nb"},
        {"name": "a" * 201},
        {"name": "a", "id": "b"},
    ):
        created = await client.post("/api/workspaces", json=body)
        renamed = await client.patch(f"/api/workspaces/{workspace.id}", json={**body, "version": 1})
        assert (created.status_code, renamed.status_code) == (422, 422)
    without_version = await client.patch(f"/api/workspaces/{workspace.id}", json={"name": "a"})
    assert without_version.status_code == 422
