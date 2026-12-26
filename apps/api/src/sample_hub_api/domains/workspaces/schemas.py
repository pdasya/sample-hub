"""Requests and responses about workspaces."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.schemas import ResponseModel


class WorkspaceSummary(ResponseModel):
    """`role` is the one of the person who asks. In their personal workspace they are the owner.

    A personal workspace has no name of its own: the web app names it in its language.
    """

    id: UUID
    is_personal: bool
    role: Role


class WorkspaceMemberSummary(ResponseModel):
    account_id: UUID
    name: str
    email: str
    role: Role
    version: int


class RoleChange(BaseModel):
    """`version` is the one of the member that the new role was chosen for."""

    model_config = ConfigDict(extra="forbid")

    role: Role
    version: int
