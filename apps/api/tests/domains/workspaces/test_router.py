from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.workspaces import Workspace
from tests.factories import (
    PASSWORD,
    make_account,
    make_account_with_password,
    make_personal_workspace,
)


async def test_only_the_owner_sees_a_personal_workspace(
    client: AsyncClient, session: AsyncSession
) -> None:
    person = await make_account_with_password(session)
    own = await make_personal_workspace(session, person)
    of_another = await make_personal_workspace(session, await make_account(session))
    # Nobody belongs to it.
    shared = Workspace()
    session.add(shared)
    await session.flush()
    await client.post("/api/session", json={"email": person.email, "password": PASSWORD})

    listed = await client.get("/api/workspaces")
    refused = [
        await client.get(f"/api/workspaces/{workspace_id}")
        for workspace_id in (of_another.id, shared.id, uuid4())
    ]

    assert listed.json() == [{"id": str(own.id), "is_personal": True, "role": "owner"}]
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
