from collections.abc import Sequence
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_member,
    make_personal_workspace,
    make_shared_workspace,
)


def members_path(workspace: Workspace, account: Account | None = None) -> str:
    path = f"/api/workspaces/{workspace.id}/members"
    return f"{path}/{account.id}" if account else path


async def sign_in(client: AsyncClient, account: Account) -> None:
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


async def change_and_remove(
    client: AsyncClient, workspace: Workspace, account: Account
) -> list[Response]:
    path = members_path(workspace, account)
    return [
        await client.patch(path, json={"role": "viewer", "version": 1}),
        await client.delete(path),
    ]


async def stored_roles(session: AsyncSession, workspace: Workspace) -> dict[object, str]:
    rows = await session.execute(
        select(WorkspaceMember.account_id, WorkspaceMember.role).where(
            WorkspaceMember.workspace_id == workspace.id
        )
    )
    return {account_id: role for account_id, role in rows}


async def stored_events(session: AsyncSession) -> Sequence[Event]:
    return (await session.scalars(select(Event).order_by(Event.id))).all()


@pytest.mark.parametrize("role", Role)
async def test_every_member_sees_the_workspace_and_its_members(
    client: AsyncClient, session: AsyncSession, role: Role
) -> None:
    owner = await make_account(session)
    person = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: role})
    await sign_in(client, person)

    opened = await client.get(f"/api/workspaces/{workspace.id}")
    listed = await client.get("/api/workspaces")
    members = await client.get(members_path(workspace))

    assert opened.json() == {
        "id": str(workspace.id),
        "is_personal": False,
        "name": workspace.name,
        "version": 1,
        "role": role,
        "can_edit": role != Role.VIEWER,
        "can_manage": role == Role.OWNER,
    }
    assert listed.json() == [opened.json()]
    assert members.json() == [
        {
            "account_id": str(account.id),
            "name": account.name,
            "email": account.email,
            "role": account_role,
            "version": 1,
        }
        for account, account_role in ((owner, Role.OWNER), (person, role))
    ]


async def test_role_in_one_workspace_gives_no_rights_in_another(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    other = await make_account(session)
    await make_shared_workspace(session, {person: Role.OWNER})
    as_viewer = await make_shared_workspace(session, {other: Role.OWNER, person: Role.VIEWER})
    foreign = await make_shared_workspace(session, {other: Role.OWNER})
    await sign_in(client, person)

    refused = await change_and_remove(client, as_viewer, other)
    hidden = [
        await client.get(f"/api/workspaces/{foreign.id}"),
        await client.get(members_path(foreign)),
        *await change_and_remove(client, foreign, other),
    ]
    unknown = await client.get(f"/api/workspaces/{uuid4()}")

    assert [(answer.status_code, answer.json()["code"]) for answer in refused] == [
        (403, "forbidden")
    ] * 2
    assert {answer.status_code for answer in hidden} == {404}
    assert all(answer.json() == unknown.json() for answer in hidden)
    assert await stored_roles(session, as_viewer) == {other.id: "owner", person.id: "viewer"}
    assert await stored_roles(session, foreign) == {other.id: "owner"}
    assert await stored_events(session) == []


async def test_member_row_does_not_open_a_personal_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    personal = await make_personal_workspace(session, await make_account(session))
    await make_member(session, personal, person, Role.OWNER)
    await sign_in(client, person)

    assert (await client.get(f"/api/workspaces/{personal.id}")).status_code == 404
    assert (await client.get("/api/workspaces")).json() == []


async def test_personal_workspace_has_no_members(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    personal = await make_personal_workspace(session, person)
    await sign_in(client, person)

    assert (await client.get(members_path(personal))).json() == []
    answers = await change_and_remove(client, personal, person)
    assert {answer.status_code for answer in answers} == {404}


async def test_owner_changes_a_role(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    person = await make_account(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    member = await make_member(session, workspace, person, Role.VIEWER)
    await sign_in(client, owner)

    answers = [
        await client.patch(
            members_path(workspace, person), json={"role": "editor", "version": version}
        )
        for version in (1, 2)
    ]

    assert [answer.status_code for answer in answers] == [204, 204]
    assert await stored_roles(session, workspace) == {owner.id: "owner", person.id: "editor"}
    (event,) = await stored_events(session)  # none for the role they already had
    assert (event.actor_id, event.action) == (owner.id, "workspace_member.role_changed")
    who = {"workspace_id": str(workspace.id), "account_id": str(person.id)}
    assert event.changes == [
        {
            "kind": "workspace_member",
            "id": str(member.id),
            "old": {**who, "role": "viewer"},
            "new": {**who, "role": "editor"},
        }
    ]


async def test_removed_member_loses_access_at_once(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    remaining = await make_account(session)
    workspace = await make_shared_workspace(session, {remaining: Role.OWNER})
    member = await make_member(session, workspace, person, Role.OWNER)
    await sign_in(client, person)

    removed = await client.delete(members_path(workspace, person))
    after = await client.get(f"/api/workspaces/{workspace.id}")

    assert (removed.status_code, after.status_code) == (204, 404)
    (event,) = await stored_events(session)
    assert (event.actor_id, event.action) == (person.id, "workspace_member.removed")
    assert event.changes == [
        {
            "kind": "workspace_member",
            "id": str(member.id),
            "old": {
                "workspace_id": str(workspace.id),
                "account_id": str(person.id),
                "role": "owner",
            },
            "new": None,
        }
    ]


async def test_last_owner_stays_the_owner(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    editor = await make_account(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, editor: Role.EDITOR})
    await sign_in(client, owner)

    answers = await change_and_remove(client, workspace, owner)
    same = await client.patch(members_path(workspace, owner), json={"role": "owner", "version": 1})

    assert [(answer.status_code, answer.json()["code"]) for answer in answers] == [
        (409, "last_owner")
    ] * 2
    assert same.status_code == 204
    assert await stored_roles(session, workspace) == {owner.id: "owner", editor.id: "editor"}
    assert await stored_events(session) == []


async def test_wrong_requests_about_a_member(client: AsyncClient, session: AsyncSession) -> None:
    owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    stranger = await make_account(session)
    path = members_path(workspace, stranger)

    signed_out = [
        await client.get(members_path(workspace)),
        *await change_and_remove(client, workspace, stranger),
    ]
    await sign_in(client, owner)
    unknown = await change_and_remove(client, workspace, stranger)
    invalid = [
        await client.patch(path, json={"role": "admin", "version": 1}),
        await client.patch(path, json={"role": "viewer"}),
        await client.patch(
            path, json={"role": "viewer", "version": 1, "account_id": str(owner.id)}
        ),
    ]

    assert {answer.status_code for answer in signed_out} == {401}
    assert {answer.status_code for answer in unknown} == {404}
    assert {answer.status_code for answer in invalid} == {422}


async def test_change_of_an_outdated_role_is_refused(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account_with_password(session)
    person = await make_account(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: Role.EDITOR})
    await sign_in(client, owner)
    path = members_path(workspace, person)

    # Both were chosen while the list still said "editor".
    first = await client.patch(path, json={"role": "viewer", "version": 1})
    second = await client.patch(path, json={"role": "owner", "version": 1})

    assert first.status_code == 204
    assert (second.status_code, second.json()["code"]) == (409, "edit_conflict")
    assert await stored_roles(session, workspace) == {owner.id: "owner", person.id: "viewer"}
    assert len(await stored_events(session)) == 1
    members = (await client.get(members_path(workspace))).json()
    assert [member["version"] for member in members] == [1, 2]
