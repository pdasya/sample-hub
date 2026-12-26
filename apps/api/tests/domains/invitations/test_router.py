from datetime import timedelta
from uuid import uuid4

import pytest
from httpx2 import AsyncClient, Response
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.invitations.service import MAX_INVITATIONS
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.auth.attempts import EMAIL_LIMIT
from sample_hub_api.shared.db.accounts import Account, EmailAttempts
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.workspaces import Invitation, Workspace, WorkspaceMember
from tests.conftest import Outbox, RunJobs
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_invitation,
    make_personal_workspace,
    make_shared_workspace,
)

EMAIL = "Invited.Person@example.com"


async def sign_in(client: AsyncClient, account: Account) -> None:
    client.cookies.clear()
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})


async def invite(
    client: AsyncClient, workspace: Workspace, email: str = EMAIL, role: str = "editor"
) -> Response:
    return await client.post(
        f"/api/workspaces/{workspace.id}/invitations", json={"email": email, "role": role}
    )


async def answer(client: AsyncClient, invitation_id: object, value: str = "accept") -> Response:
    return await client.post(f"/api/invitations/{invitation_id}/answer", json={"answer": value})


async def state(client: AsyncClient, invitation_id: object) -> str:
    return str((await client.get(f"/api/invitations/{invitation_id}")).json()["state"])


async def role_of(session: AsyncSession, workspace: Workspace, account: Account) -> str | None:
    role: str | None = await session.scalar(
        select(WorkspaceMember.role).where(
            WorkspaceMember.workspace_id == workspace.id, WorkspaceMember.account_id == account.id
        )
    )
    return role


@pytest.fixture
async def owner(session: AsyncSession) -> Account:
    return await make_account_with_password(session)


@pytest.fixture
async def workspace(session: AsyncSession, owner: Account) -> Workspace:
    return await make_shared_workspace(session, {owner: Role.OWNER})


async def test_invited_person_joins_with_the_role_through_the_link(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    run_jobs: RunJobs,
    owner: Account,
    workspace: Workspace,
) -> None:
    await sign_in(client, owner)
    invited = await invite(client, workspace)
    await run_jobs()
    client.cookies.clear()

    (email,) = outbox.emails
    link = f"https://hub.example.com/invitations/{invited.json()['id']}"
    assert invited.status_code == 201
    assert email.to == EMAIL
    assert link in email.as_text() and owner.email in email.as_text()

    # Without signing in, as the link opens.
    seen = await client.get(f"/api/invitations/{invited.json()['id']}")
    assert seen.json() == {
        "state": "open",
        "details": {
            "email": EMAIL,
            "workspace_name": workspace.name,
            "role": "editor",
            "invited_by_name": owner.name,
            "invited_by_email": owner.email,
            "expires_at": invited.json()["expires_at"],
        },
    }

    # The account is created after the invitation, in another letter case.
    person = await make_account_with_password(session, email=EMAIL.lower())
    await sign_in(client, person)
    accepted = await answer(client, invited.json()["id"])

    assert accepted.json() == {"workspace_id": str(workspace.id)}
    assert (await client.get(f"/api/workspaces/{workspace.id}")).json()["role"] == "editor"
    assert await state(client, invited.json()["id"]) == "accepted"


async def test_email_holds_no_text_that_a_stranger_could_choose(
    client: AsyncClient, session: AsyncSession, outbox: Outbox, run_jobs: RunJobs
) -> None:
    owner = await make_account_with_password(session, name="http://invented-name.example.com")
    workspace = await make_shared_workspace(session, {owner: Role.OWNER})
    await sign_in(client, owner)

    await invite(client, workspace)
    await run_jobs()

    (email,) = outbox.emails
    for chosen in (owner.name, workspace.name or ""):
        assert chosen not in email.subject + email.as_text()


async def test_actions_are_events_without_the_address(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    person = await make_account_with_password(session, email=EMAIL)
    await sign_in(client, owner)
    first = (await invite(client, workspace)).json()["id"]
    second = (await invite(client, workspace, role="viewer")).json()["id"]
    await sign_in(client, person)
    await answer(client, second)

    events = (await session.scalars(select(Event).order_by(Event.id))).all()
    assert [(event.actor_id, event.action) for event in events] == [
        (owner.id, "invitation.created"),
        (owner.id, "invitation.created"),
        (person.id, "invitation.accepted"),
    ]
    replaced, created = events[1].changes
    assert (replaced["id"], replaced["new"]["outcome"]) == (first, "replaced")
    assert (created["id"], created["new"]["role"]) == (second, "viewer")
    ended, joined = events[2].changes
    assert (ended["old"]["outcome"], ended["new"]["outcome"]) == (None, "accepted")
    assert joined["kind"] == "workspace_member"
    assert joined["new"] == {
        "workspace_id": str(workspace.id),
        "account_id": str(person.id),
        "role": "viewer",
    }
    assert "example.com" not in str([event.changes for event in events]).lower()


async def test_inviting_again_replaces_the_open_invitation(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    await sign_in(client, owner)
    old = await make_invitation(session, workspace, owner, email=EMAIL.lower())

    new = (await invite(client, workspace)).json()["id"]

    listed = await client.get(f"/api/workspaces/{workspace.id}/invitations")
    assert [invitation["id"] for invitation in listed.json()] == [new]
    assert await state(client, old.id) == "replaced"
    await sign_in(client, await make_account_with_password(session, email=EMAIL))
    refused = await answer(client, old.id)
    assert (refused.status_code, refused.json()["code"]) == (410, "invitation_ended")


async def test_other_account_can_neither_accept_nor_decline(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    invitation = await make_invitation(session, workspace, owner, email=EMAIL)
    other = await make_account_with_password(session)
    await sign_in(client, other)

    for value in ("accept", "decline"):
        refused = await answer(client, invitation.id, value)
        assert (refused.status_code, refused.json()["code"]) == (403, "wrong_account")

    assert await state(client, invitation.id) == "open"
    assert await role_of(session, workspace, other) is None


@pytest.mark.parametrize("end", ["accept", "decline", "revoke", "expire"])
async def test_ended_invitation_says_how_and_lets_nobody_in(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace, end: str
) -> None:
    person = await make_account_with_password(session, email=EMAIL)
    invitation = await make_invitation(
        session,
        workspace,
        owner,
        email=EMAIL,
        created_at=func.now() - timedelta(days=8),
        expires_at=func.now() + timedelta(days=-1 if end == "expire" else 1),
    )
    if end == "revoke":
        await sign_in(client, owner)
        revoked = await client.delete(f"/api/workspaces/{workspace.id}/invitations/{invitation.id}")
        assert revoked.status_code == 204
    await sign_in(client, person)
    if end in ("accept", "decline"):
        assert (await answer(client, invitation.id, end)).status_code == 200
    role = await role_of(session, workspace, person)

    refused = await answer(client, invitation.id)

    assert (refused.status_code, refused.json()["code"]) == (410, "invitation_ended")
    assert await role_of(session, workspace, person) == role
    assert role == ("viewer" if end == "accept" else None)
    ended = {"accept": "accepted", "decline": "declined", "revoke": "revoked", "expire": "expired"}
    seen = await client.get(f"/api/invitations/{invitation.id}")
    assert seen.json() == {"state": ended[end], "details": None}


async def test_removed_member_cannot_come_back_with_the_old_invitation(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    person = await make_account_with_password(session, email=EMAIL)
    invitation = await make_invitation(session, workspace, owner, email=EMAIL)
    await sign_in(client, person)
    await answer(client, invitation.id)
    await sign_in(client, owner)
    await client.delete(f"/api/workspaces/{workspace.id}/members/{person.id}")

    await sign_in(client, person)

    assert (await answer(client, invitation.id)).status_code == 410
    assert await role_of(session, workspace, person) is None


@pytest.mark.parametrize("is_removed", [True, False])
async def test_former_owner_cannot_come_back_with_an_invitation_of_their_own(
    client: AsyncClient, session: AsyncSession, owner: Account, is_removed: bool
) -> None:
    former = await make_account(session)
    second_account = await make_account_with_password(session, email=EMAIL)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, former: Role.OWNER})
    invitation = await make_invitation(session, workspace, former, email=EMAIL, role=Role.OWNER)
    other = await make_invitation(session, workspace, owner)
    await sign_in(client, owner)

    path = f"/api/workspaces/{workspace.id}/members/{former.id}"
    if is_removed:
        await client.delete(path)
    else:
        await client.patch(path, json={"role": "editor", "version": 1})

    await sign_in(client, second_account)
    assert (await answer(client, invitation.id)).status_code == 410
    assert await role_of(session, workspace, second_account) is None
    assert await state(client, invitation.id) == "revoked"
    assert await state(client, other.id) == "open"
    event = (await session.scalars(select(Event))).one()
    assert [change["kind"] for change in event.changes] == ["workspace_member", "invitation"]


@pytest.mark.parametrize("role", [Role.EDITOR, Role.VIEWER])
async def test_only_owners_invite_and_revoke(
    client: AsyncClient, session: AsyncSession, owner: Account, role: Role
) -> None:
    person = await make_account_with_password(session)
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: role})
    invitation = await make_invitation(session, workspace, owner)
    await sign_in(client, person)
    path = f"/api/workspaces/{workspace.id}/invitations"

    assert (await invite(client, workspace)).status_code == 403
    assert (await client.delete(f"{path}/{invitation.id}")).status_code == 403
    listed = (await client.get(path)).json()
    assert [(row["id"], row["invited_by_name"]) for row in listed] == [
        (str(invitation.id), owner.name)
    ]


async def test_strangers_do_not_see_the_workspace(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    invitation = await make_invitation(session, workspace, owner)
    await sign_in(client, await make_account_with_password(session))
    path = f"/api/workspaces/{workspace.id}/invitations"

    assert (await client.get(path)).status_code == 404
    assert (await invite(client, workspace)).status_code == 404
    assert (await client.delete(f"{path}/{invitation.id}")).status_code == 404


async def test_not_signed_in(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    invitation = await make_invitation(session, workspace, owner)

    assert (await invite(client, workspace)).status_code == 401
    assert (await answer(client, invitation.id)).status_code == 401


async def test_nobody_can_be_invited_into_a_personal_workspace(
    client: AsyncClient, session: AsyncSession, owner: Account
) -> None:
    workspace = await make_personal_workspace(session, owner)
    await sign_in(client, owner)

    refused = await invite(client, workspace)

    assert refused.status_code == 403
    assert await session.scalar(select(func.count()).select_from(Invitation)) == 0
    listed = await client.get(f"/api/workspaces/{workspace.id}/invitations")
    assert listed.json() == []


async def test_member_is_not_invited_again(
    client: AsyncClient, session: AsyncSession, owner: Account
) -> None:
    person = await make_account(session, email=EMAIL.lower())
    workspace = await make_shared_workspace(session, {owner: Role.OWNER, person: Role.VIEWER})
    await sign_in(client, owner)

    refused = await invite(client, workspace)

    assert (refused.status_code, refused.json()["code"]) == (409, "already_member")


async def test_invitation_of_another_workspace_is_not_revoked(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    stranger = await make_account(session)
    other = await make_shared_workspace(session, {stranger: Role.OWNER})
    invitation = await make_invitation(session, other, stranger)
    await sign_in(client, owner)

    response = await client.delete(f"/api/workspaces/{workspace.id}/invitations/{invitation.id}")

    assert response.status_code == 404
    assert await state(client, invitation.id) == "open"


async def test_unknown_invitation(client: AsyncClient, owner: Account) -> None:
    await sign_in(client, owner)

    assert (await client.get(f"/api/invitations/{uuid4()}")).status_code == 404
    assert (await answer(client, uuid4())).status_code == 404


async def test_person_can_invite_only_so_many_people_a_day(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    await make_invitation(session, workspace, owner, created_at=func.now() - timedelta(days=2))
    for _ in range(MAX_INVITATIONS - 1):
        await make_invitation(session, workspace, owner)
    await sign_in(client, owner)

    last = await invite(client, workspace)
    refused = await invite(client, workspace, "another@example.com")

    assert last.status_code == 201
    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_invitations")
    # The refused one does not use up the emails of the address.
    assert await session.scalar(select(func.count()).select_from(EmailAttempts)) == 1
    assert 0 < int(refused.headers["Retry-After"]) <= 24 * 60 * 60


async def test_expired_invitation_leaves_the_list_after_a_month(
    client: AsyncClient, session: AsyncSession, owner: Account, workspace: Workspace
) -> None:
    for days in (31, 29):
        await make_invitation(
            session,
            workspace,
            owner,
            email=f"{days}@example.com",
            created_at=func.now() - timedelta(days=40),
            expires_at=func.now() - timedelta(days=days),
        )
    await sign_in(client, owner)

    listed = await client.get(f"/api/workspaces/{workspace.id}/invitations")

    assert [(row["email"], row["has_expired"]) for row in listed.json()] == [
        ("29@example.com", True)
    ]


async def test_one_address_gets_only_so_many_emails(
    client: AsyncClient, owner: Account, workspace: Workspace
) -> None:
    await sign_in(client, owner)
    for _ in range(EMAIL_LIMIT.max_attempts):
        assert (await invite(client, workspace)).status_code == 201

    refused = await invite(client, workspace)

    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_attempts")


async def test_email_is_sent_once_and_not_for_a_revoked_invitation(
    client: AsyncClient,
    session: AsyncSession,
    outbox: Outbox,
    run_jobs: RunJobs,
    owner: Account,
    workspace: Workspace,
) -> None:
    await sign_in(client, owner)
    path = f"/api/workspaces/{workspace.id}/invitations"
    revoked = (await invite(client, workspace, "revoked@example.com")).json()
    await client.delete(f"{path}/{revoked['id']}")
    sent = (await invite(client, workspace)).json()
    # The worker can run a job twice.
    await session.execute(
        text(
            "INSERT INTO procrastinate_jobs (queue_name, task_name, args)"
            " SELECT queue_name, task_name, args FROM procrastinate_jobs"
        )
    )

    await run_jobs()

    assert sent["email_sent_at"] is None
    assert [email.to for email in outbox.emails] == [EMAIL]
    (listed,) = (await client.get(path)).json()
    assert listed["email_sent_at"] is not None


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not an address", "role": "viewer"},
        {"email": EMAIL, "role": "admin"},
        {"email": EMAIL, "role": "viewer", "workspace_id": str(uuid4())},
    ],
)
async def test_wrong_input(
    client: AsyncClient, owner: Account, workspace: Workspace, body: dict[str, str]
) -> None:
    await sign_in(client, owner)

    response = await client.post(f"/api/workspaces/{workspace.id}/invitations", json=body)

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"email": "not an address"}, "invitations_email_check"),
        ({"role": "admin"}, "invitations_role_check"),
        ({"outcome": "invented"}, "invitations_outcome_check"),
        ({"expires_at": func.now() - timedelta(days=1)}, "invitations_expires_at_check"),
        ({"email": EMAIL.upper()}, "invitations_open_key"),
    ],
)
async def test_database_refuses(
    session: AsyncSession,
    owner: Account,
    workspace: Workspace,
    values: dict[str, object],
    constraint: str,
) -> None:
    await make_invitation(session, workspace, owner, email=EMAIL)

    with pytest.raises(IntegrityError, match=constraint):
        await make_invitation(session, workspace, owner, **values)


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM invitations",
        "UPDATE invitations SET role = 'owner'",
        "UPDATE invitations SET email = 'other@example.com'",
        "UPDATE invitations SET expires_at = now()",
    ],
)
async def test_api_has_no_right_to(session: AsyncSession, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
