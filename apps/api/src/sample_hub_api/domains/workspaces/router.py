"""Routes for the workspaces of the signed-in person."""

from fastapi import APIRouter

from sample_hub_api.domains.workspaces import service
from sample_hub_api.domains.workspaces.schemas import WorkspaceSummary
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.workspace import OpenWorkspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("")
async def list_workspaces(
    account: SignedInAccount, session: DatabaseSession
) -> list[WorkspaceSummary]:
    """The workspaces that this person can open. The personal one is always among them."""
    workspaces = await service.list_workspaces(session, account.id)
    return [WorkspaceSummary.model_validate(workspace) for workspace in workspaces]


@router.get("/{workspace_id}")
async def get_workspace(workspace: OpenWorkspace) -> WorkspaceSummary:
    """404 with `not_found` also for a workspace that exists but is not open to this person."""
    return WorkspaceSummary.model_validate(workspace)
