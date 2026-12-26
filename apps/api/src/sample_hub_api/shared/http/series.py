"""The series that a request is about, and the right to do there what the request asks for."""

from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException

from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.access.series import find_series_role
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.workspace import OpenWorkspace


@dataclass(frozen=True, slots=True)
class SeriesAccess:
    """A series that a person may open, its workspace, and the role of the person in the series."""

    workspace: Workspace
    series_id: UUID
    role: Role


@dataclass(frozen=True, slots=True)
class RequireSeries:
    """The access check of a route with `{workspace_id}` and `{series_id}` in its path.

    404 if the person may not open the workspace or the series, as if it did not exist. 403 if they
    may open it, but their role in the series does not allow the action. Access to a series in a
    personal workspace cannot be managed: nobody else may open it.
    """

    action: Action

    async def __call__(
        self,
        series_id: UUID,
        access: OpenWorkspace,
        account: SignedInAccount,
        session: DatabaseSession,
    ) -> SeriesAccess:
        role = await find_series_role(session, account.id, access.workspace.id, series_id)
        if role is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "No such series")
        is_fixed = self.action == Action.MANAGE and access.workspace.is_personal
        if is_fixed or not may(role, self.action):
            raise HTTPException(HTTPStatus.FORBIDDEN, "This cannot be done here with this role")
        return SeriesAccess(access.workspace, series_id, role)


# A route about a series, or about anything inside it, takes the one that matches what it does.
# `tests/test_access.py` fails without any.
OpenSeries = Annotated[SeriesAccess, Depends(RequireSeries(Action.VIEW))]
EditableSeries = Annotated[SeriesAccess, Depends(RequireSeries(Action.EDIT))]
ManagedSeries = Annotated[SeriesAccess, Depends(RequireSeries(Action.MANAGE))]
