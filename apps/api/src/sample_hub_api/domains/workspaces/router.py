"""Routes for the workspaces of the signed-in person and their members."""

from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from uuid import UUID

from fastapi import APIRouter, HTTPException

from sample_hub_api.domains.workspaces import service
from sample_hub_api.domains.workspaces.schemas import (
    RoleChange,
    WorkspaceMemberSummary,
    WorkspaceName,
    WorkspaceRenaming,
    WorkspaceSummary,
)
from sample_hub_api.shared.access.roles import Action, Role, may
from sample_hub_api.shared.access.workspaces import WorkspaceAccess, list_open_workspaces
from sample_hub_api.shared.errors import ApiError
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount
from sample_hub_api.shared.http.workspace import ManagedWorkspace, OpenWorkspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("")
async def list_workspaces(
    account: SignedInAccount, session: DatabaseSession
) -> list[WorkspaceSummary]:
    """The workspaces that this person can open. The personal one is always among them."""
    return [_summary(access) for access in await list_open_workspaces(session, account.id)]


@router.post("", status_code=HTTPStatus.CREATED)
async def create_workspace(
    body: WorkspaceName, account: SignedInAccount, session: DatabaseSession
) -> WorkspaceSummary:
    """A new shared workspace. The person who creates it is its owner and only member."""
    workspace = await service.create_workspace(session, account.id, body.name)
    return _summary(WorkspaceAccess(workspace, Role.OWNER))


@router.get("/{workspace_id}")
async def get_workspace(access: OpenWorkspace) -> WorkspaceSummary:
    """404 with `not_found` also for a workspace that exists but is not open to this person."""
    return _summary(access)


@router.patch("/{workspace_id}")
async def rename_workspace(
    body: WorkspaceRenaming,
    access: ManagedWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> WorkspaceSummary:
    """Only for owners. 403 with `forbidden` also for a personal workspace, which has no name. 409
    with `edit_conflict` if it was renamed after it was loaded.
    """
    with _refusals():
        await service.rename_workspace(session, actor.id, access.workspace, body.name, body.version)
    return _summary(access)


@router.get("/{workspace_id}/members")
async def list_workspace_members(
    access: OpenWorkspace, session: DatabaseSession
) -> list[WorkspaceMemberSummary]:
    """Everyone in a shared workspace. The list of a personal one is empty: it has no members."""
    return [
        WorkspaceMemberSummary(
            account_id=account_id, name=name, email=email, role=Role(role), version=version
        )
        for account_id, name, email, role, version in await service.list_members(
            session, access.workspace.id
        )
    ]


@router.patch("/{workspace_id}/members/{account_id}", status_code=HTTPStatus.NO_CONTENT)
async def change_member_role(
    account_id: UUID,
    body: RoleChange,
    access: ManagedWorkspace,
    actor: SignedInAccount,
    session: DatabaseSession,
) -> None:
    """Only for owners. 409 with `last_owner` if nobody else is an owner, and with `edit_conflict`
    if the role was changed after the list was loaded. The open invitations of someone who is no
    owner any more are revoked.
    """
    with _refusals():
        await service.change_role(
            session, actor.id, access.workspace.id, account_id, body.role, body.version
        )


@router.delete("/{workspace_id}/members/{account_id}", status_code=HTTPStatus.NO_CONTENT)
async def remove_workspace_member(
    account_id: UUID, access: ManagedWorkspace, actor: SignedInAccount, session: DatabaseSession
) -> None:
    """Closes the workspace to this person at once. Their account and what they added stay, also
    the series that they own, but their roles in other series are removed and their open
    invitations revoked.

    Only for owners. 409 with `last_owner` if nobody else is an owner.
    """
    with _refusals():
        await service.remove_member(session, actor.id, access.workspace.id, account_id)


def _summary(access: WorkspaceAccess) -> WorkspaceSummary:
    return WorkspaceSummary(
        id=access.workspace.id,
        is_personal=access.workspace.is_personal,
        name=access.workspace.name,
        version=access.workspace.version,
        role=access.role,
        can_edit=may(access.role, Action.EDIT),
        can_manage=not access.workspace.is_personal and may(access.role, Action.MANAGE),
    )


@contextmanager
def _refusals() -> Iterator[None]:
    try:
        yield
    except service.PersonalWorkspaceError as error:
        raise HTTPException(HTTPStatus.FORBIDDEN, "A personal workspace has no name") from error
    except service.MemberNotFoundError as error:
        raise HTTPException(HTTPStatus.NOT_FOUND, "No such member") from error
    except service.NotAllowedError as error:
        raise HTTPException(HTTPStatus.FORBIDDEN, "The role does not allow this") from error
    except service.EditConflictError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "edit_conflict", "Someone else changed this in the meantime"
        ) from error
    except service.LastOwnerError as error:
        raise ApiError(
            HTTPStatus.CONFLICT, "last_owner", "The workspace needs another owner first"
        ) from error
