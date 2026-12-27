"""Requests and responses about workspaces."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.schemas import NameText, ResponseModel


class WorkspaceSummary(ResponseModel):
    """`role` is the one of the person who asks. In their personal workspace they are the owner.

    `name` is null exactly for a personal workspace: the web app names it in its language.
    `can_manage` says whether this person may rename it, invite people and change its members, so
    that the web app shows the buttons for it. Never for a personal workspace. `can_edit` says
    whether they may add data, such as a new series.
    """

    id: UUID
    is_personal: bool
    name: str | None
    version: int
    role: Role
    can_edit: bool
    can_manage: bool


class WorkspaceMemberSummary(ResponseModel):
    account_id: UUID
    name: str
    email: str
    role: Role
    version: int


class WorkspaceName(BaseModel):
    """Names can repeat. Spaces around a name are removed."""

    model_config = ConfigDict(extra="forbid")

    name: NameText


class WorkspaceRenaming(WorkspaceName):
    """`version` is the one of the workspace that the new name was chosen for."""

    version: int


class RoleChange(BaseModel):
    """`version` is the one of the member that the new role was chosen for."""

    model_config = ConfigDict(extra="forbid")

    role: Role
    version: int
