from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.samples import GroupAccess, Series, SeriesMember
from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_member,
    make_personal_workspace,
    make_series,
    make_series_member,
    make_shared_workspace,
)


async def sign_in(client: AsyncClient, account: Account) -> None:
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


def path_of(series: Series) -> str:
    return f"/api/workspaces/{series.workspace_id}/series/{series.id}"


def code(answer: Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["code"]


async def make_group(
    session: AsyncSession, role: Role, **series_values: Any
) -> tuple[Account, Account, Workspace, Series]:
    """A person with this role in the workspace, and a series there that belongs to an Editor."""
    person = await make_account_with_password(session)
    series_owner = await make_account_with_password(session)
    workspace = await make_shared_workspace(
        session,
        {person: role, series_owner: Role.EDITOR, await make_account(session): Role.OWNER},
    )
    series = await make_series(session, workspace, series_owner, **series_values)
    return person, series_owner, workspace, series


async def rename(client: AsyncClient, series: Series) -> Response:
    """Without a real change, so that it can be repeated."""
    return await client.patch(
        path_of(series), json={"name": series.name, "formula": None, "version": 1}
    )


@pytest.mark.parametrize("role", Role)
async def test_a_new_series_is_seen_by_all_and_changed_by_its_owner(
    client: AsyncClient, session: AsyncSession, role: Role
) -> None:
    """Also an owner of the workspace does not change it."""
    person, series_owner, _, series = await make_group(session, role)

    await sign_in(client, person)
    seen = (await client.get(path_of(series))).json()
    refused = await rename(client, series)
    await sign_in(client, series_owner)
    by_owner = await rename(client, series)

    assert (seen["group_access"], seen["can_edit"], seen["can_manage"]) == ("view", False, False)
    assert code(refused) == (403, "forbidden")
    assert (by_owner.status_code, by_owner.json()["can_manage"]) == (200, True)


@pytest.mark.parametrize("role", Role)
async def test_a_closed_series_does_not_seem_to_exist(
    client: AsyncClient, session: AsyncSession, role: Role
) -> None:
    person, series_owner, workspace, series = await make_group(
        session, role, group_access=GroupAccess.NONE
    )
    path = f"/api/workspaces/{workspace.id}/series"
    await sign_in(client, person)

    listed = await client.get(path)
    by_link = await client.get(path_of(series))
    unknown = await client.get(f"{path}/{uuid4()}")
    answers = [
        await rename(client, series),
        *await send_access(client, series, person.id),
    ]
    await sign_in(client, series_owner)
    listed_for_owner = await client.get(path)

    assert listed.json() == []
    assert by_link.status_code == 404
    assert by_link.json() == unknown.json()
    assert {code(answer) for answer in answers} == {(404, "not_found")}
    assert [item["id"] for item in listed_for_owner.json()] == [str(series.id)]


@pytest.mark.parametrize(
    ("role", "group_access", "direct_role", "expected"),
    [
        # The higher one applies, wherever it comes from.
        (Role.VIEWER, GroupAccess.VIEW, Role.EDITOR, "editor"),
        (Role.EDITOR, GroupAccess.EDIT, Role.VIEWER, "editor"),
        (Role.EDITOR, GroupAccess.EDIT, None, "editor"),
        (Role.OWNER, GroupAccess.EDIT, None, "editor"),
        # Opening a series for everyone gives no more than the role in the workspace.
        (Role.VIEWER, GroupAccess.EDIT, None, "viewer"),
        # A role of one's own stays when the series is closed.
        (Role.VIEWER, GroupAccess.NONE, Role.EDITOR, "editor"),
        (Role.OWNER, GroupAccess.NONE, Role.VIEWER, "viewer"),
        (Role.OWNER, GroupAccess.NONE, None, None),
    ],
)
async def test_the_higher_role_applies(
    client: AsyncClient,
    session: AsyncSession,
    role: Role,
    group_access: GroupAccess,
    direct_role: Role | None,
    expected: str | None,
) -> None:
    person, series_owner, _, series = await make_group(session, role, group_access=group_access)
    if direct_role:
        await make_series_member(session, series, person, direct_role)

    await sign_in(client, person)
    seen, changed = await client.get(path_of(series)), await rename(client, series)
    await sign_in(client, series_owner)
    members = (await client.get(f"{path_of(series)}/members")).json()

    assert seen.status_code == (200 if expected else 404)
    assert changed.status_code == {"editor": 200, "viewer": 403, None: 404}[expected]
    (listed,) = (member for member in members if member["account_id"] == str(person.id))
    assert (listed["role"], listed["direct_role"]) == (expected, direct_role)


@pytest.mark.parametrize("group_access", GroupAccess)
async def test_removing_the_owner_of_a_series_opens_nothing_that_was_closed(
    client: AsyncClient, session: AsyncSession, group_access: GroupAccess
) -> None:
    """Owners of the workspace only edit in their place what they could see before."""
    owner, series_owner, workspace, series = await make_group(
        session, Role.OWNER, group_access=group_access
    )
    helper = await make_account_with_password(session)
    await make_member(session, workspace, helper, Role.VIEWER)
    await make_series_member(session, series, helper, Role.EDITOR)
    await sign_in(client, owner)

    before = await client.get(path_of(series))
    removed = await client.delete(f"/api/workspaces/{workspace.id}/members/{series_owner.id}")
    seen, changed = await client.get(path_of(series)), await rename(client, series)
    _, *managing = await send_access(client, series, owner.id)
    await sign_in(client, helper)
    for_helper = await rename(client, series)
    await make_member(session, workspace, series_owner, Role.VIEWER)
    await sign_in(client, series_owner)
    for_returned = await client.get(path_of(series))

    is_closed = group_access == GroupAccess.NONE
    assert removed.status_code == 204
    assert before.status_code == seen.status_code == (404 if is_closed else 200)
    assert changed.status_code == (404 if is_closed else 200)
    assert {answer.status_code for answer in managing} == {404 if is_closed else 403}
    assert for_helper.status_code == 200
    assert for_returned.json()["can_manage"] is True
    members = await session.scalars(select(SeriesMember.account_id))
    assert members.all() == [helper.id]


async def test_the_owner_opens_and_closes_a_series(
    client: AsyncClient, session: AsyncSession
) -> None:
    _, series_owner, _, series = await make_group(session, Role.EDITOR)
    await sign_in(client, series_owner)
    path = f"{path_of(series)}/access"

    closed = await client.patch(path, json={"group_access": "none", "version": 1})
    repeated = await client.patch(path, json={"group_access": "none", "version": 2})
    outdated = await client.patch(path, json={"group_access": "edit", "version": 1})
    wrong = await client.patch(path, json={"group_access": "all", "version": 2})

    assert (closed.json()["group_access"], closed.json()["version"]) == ("none", 2)
    assert repeated.json() == closed.json()
    assert code(outdated) == (409, "edit_conflict")
    assert code(wrong) == (422, "validation_error")
    event = (await session.scalars(select(Event))).one()
    assert (event.actor_id, event.action) == (series_owner.id, "series.access_changed")
    assert event.changes == [
        {
            "kind": "series",
            "id": str(series.id),
            "old": {"group_access": "view"},
            "new": {"group_access": "none"},
        }
    ]


async def test_a_role_is_given_changed_and_removed(
    client: AsyncClient, session: AsyncSession
) -> None:
    person, series_owner, _, series = await make_group(session, Role.VIEWER)
    await sign_in(client, series_owner)
    path = f"{path_of(series)}/members/{person.id}"

    async def listed() -> dict[str, Any]:
        members = (await client.get(f"{path_of(series)}/members")).json()
        (found,) = (member for member in members if member["account_id"] == str(person.id))
        return dict(found)

    not_yet = await client.put(path, json={"role": "editor", "previous_role": "viewer"})
    given = await client.put(path, json={"role": "editor", "previous_role": None})
    after_giving = await listed()
    twice = await client.put(path, json={"role": "viewer", "previous_role": None})
    changed = await client.put(path, json={"role": "viewer", "previous_role": "editor"})
    unchanged = await client.put(path, json={"role": "viewer", "previous_role": "viewer"})
    removed = await client.delete(path)
    again = await client.delete(path)

    assert {answer.status_code for answer in (given, changed, unchanged, removed)} == {204}
    assert code(not_yet) == code(twice) == (409, "edit_conflict")
    assert code(again) == (404, "not_found")
    assert after_giving == {
        "account_id": str(person.id),
        "name": person.name,
        "email": person.email,
        "role": "editor",
        "direct_role": "editor",
        "group_role": "viewer",
    }
    assert await listed() == {
        **after_giving,
        "role": "viewer",
        "direct_role": None,
    }
    events = (await session.scalars(select(Event).order_by(Event.id))).all()
    assert [event.action for event in events] == [
        "series_member.added",
        "series_member.role_changed",
        "series_member.removed",
    ]
    who = {"series_id": str(series.id), "account_id": str(person.id)}
    editor, viewer = {**who, "role": "editor"}, {**who, "role": "viewer"}
    assert [(event.changes[0]["old"], event.changes[0]["new"]) for event in events] == [
        (None, editor),
        (editor, viewer),
        (viewer, None),
    ]


async def test_only_members_of_the_workspace_get_a_role(
    client: AsyncClient, session: AsyncSession
) -> None:
    person, series_owner, _, series = await make_group(session, Role.EDITOR)
    stranger = await make_account(session)
    await sign_in(client, series_owner)
    members = f"{path_of(series)}/members"
    role = {"role": "editor", "previous_role": None}

    to_stranger = await client.put(f"{members}/{stranger.id}", json=role)
    to_owner = await client.put(f"{members}/{series_owner.id}", json=role)
    as_owner = await client.put(f"{members}/{person.id}", json={**role, "role": "owner"})

    assert code(to_stranger) == (404, "not_found")
    assert code(to_owner) == (403, "forbidden")
    assert code(as_owner) == (422, "validation_error")
    assert (await session.scalars(select(SeriesMember))).all() == []
    assert (await session.scalars(select(Event))).all() == []


async def send_access(client: AsyncClient, series: Series, account_id: UUID) -> list[Response]:
    """Every route for access, first the one that reads."""
    path = path_of(series)
    return [
        await client.get(f"{path}/members"),
        await client.patch(f"{path}/access", json={"group_access": "edit", "version": 1}),
        await client.put(
            f"{path}/members/{account_id}", json={"role": "editor", "previous_role": None}
        ),
        await client.delete(f"{path}/members/{account_id}"),
    ]


async def test_only_the_owner_of_a_series_manages_access(
    client: AsyncClient, session: AsyncSession
) -> None:
    editor, _, _, series = await make_group(session, Role.OWNER)
    await make_series_member(session, series, editor, Role.EDITOR)
    stranger = await make_account_with_password(session)

    signed_out = await send_access(client, series, editor.id)
    await sign_in(client, editor)
    as_editor = await send_access(client, series, editor.id)
    await sign_in(client, stranger)
    as_stranger = await send_access(client, series, stranger.id)

    assert {code(answer) for answer in signed_out} == {(401, "not_signed_in")}
    assert as_editor[0].status_code == 200
    assert {code(answer) for answer in as_editor[1:]} == {(403, "forbidden")}
    assert {code(answer) for answer in as_stranger} == {(404, "not_found")}
    assert (await session.scalars(select(Event))).all() == []


async def test_access_to_a_series_in_a_personal_workspace_cannot_be_managed(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    series = await make_series(session, await make_personal_workspace(session, person), person)
    await sign_in(client, person)

    seen = (await client.get(path_of(series))).json()
    answers = await send_access(client, series, person.id)

    assert (seen["can_edit"], seen["can_manage"]) == (True, False)
    assert [(member["role"], member["group_role"]) for member in answers[0].json()] == [
        ("owner", "viewer")
    ]
    assert {code(answer) for answer in answers[1:]} == {(403, "forbidden")}


async def test_leaving_the_workspace_removes_the_roles_in_its_series(
    client: AsyncClient, session: AsyncSession
) -> None:
    owner = await make_account_with_password(session)
    person = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: Role.VIEWER})
    series = await make_series(session, workspace, owner)
    member = await make_series_member(session, series, person, Role.EDITOR)
    elsewhere = await make_shared_workspace(session, {owner: Role.OWNER, person: Role.VIEWER})
    kept = await make_series_member(
        session, await make_series(session, elsewhere, owner), person, Role.EDITOR
    )
    await sign_in(client, owner)

    removed = await client.delete(f"/api/workspaces/{workspace.id}/members/{person.id}")
    await make_member(session, workspace, person, Role.VIEWER)
    await sign_in(client, person)
    after_return = await client.get(path_of(series))

    assert removed.status_code == 204
    assert after_return.json()["can_edit"] is False
    assert (await session.scalars(select(SeriesMember.id))).all() == [kept.id]
    event = (await session.scalars(select(Event))).one()
    assert event.action == "workspace_member.removed"
    assert event.changes[1:] == [
        {
            "kind": "series_member",
            "id": str(member.id),
            "old": {
                "series_id": str(series.id),
                "account_id": str(person.id),
                "role": "editor",
            },
            "new": None,
        }
    ]
