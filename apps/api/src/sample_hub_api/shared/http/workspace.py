"""The workspace that a request is about."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from sample_hub_api.shared.access.workspaces import find_workspace
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount


async def get_open_workspace(
    workspace_id: UUID, account: SignedInAccount, session: DatabaseSession
) -> Workspace:
    workspace = await find_workspace(session, account.id, workspace_id)
    if workspace is None:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such workspace")
    return workspace


# For a route with `{workspace_id}` in its path. Refuses everyone who may not open the workspace.
OpenWorkspace = Annotated[Workspace, Depends(get_open_workspace)]
