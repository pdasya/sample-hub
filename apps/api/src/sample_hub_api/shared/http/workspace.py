"""The workspace that a request is about, and the right to do there what the request asks for."""

from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from sample_hub_api.shared.access.roles import Action, may
from sample_hub_api.shared.access.workspaces import WorkspaceAccess, find_workspace
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount


@dataclass(frozen=True, slots=True)
class RequireWorkspace:
    """The access check of a route with `{workspace_id}` in its path.

    404 if the person may not open the workspace, as if it did not exist. 403 if they may open it,
    but their role does not allow the action.
    """

    action: Action

    async def __call__(
        self, workspace_id: UUID, account: SignedInAccount, session: DatabaseSession
    ) -> WorkspaceAccess:
        access = await find_workspace(session, account.id, workspace_id)
        if access is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "No such workspace")
        if not may(access.role, self.action):
            raise HTTPException(HTTPStatus.FORBIDDEN, "The role does not allow this")
        return access


# A route takes the one that matches what it does. `tests/test_access.py` fails without any, and if
# a route that changes something only asks for the right to open.
OpenWorkspace = Annotated[WorkspaceAccess, Depends(RequireWorkspace(Action.VIEW))]
EditableWorkspace = Annotated[WorkspaceAccess, Depends(RequireWorkspace(Action.EDIT))]
ManagedWorkspace = Annotated[WorkspaceAccess, Depends(RequireWorkspace(Action.MANAGE))]
