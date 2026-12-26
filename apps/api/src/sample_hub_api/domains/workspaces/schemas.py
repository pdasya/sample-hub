"""Requests and responses about workspaces."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.schemas import NameText, ResponseModel


class WorkspaceSummary(ResponseModel):
    """`role` is the one of the person who asks. In their personal workspace they are the owner.

    `name` is null exactly for a personal workspace: the web app names it in its language.
    """

    id: UUID
    is_personal: bool
    name: str | None
    role: Role


class WorkspaceMemberSummary(ResponseModel):
    account_id: UUID
    name: str
    email: str
    role: Role


class WorkspaceName(BaseModel):
    """Names can repeat. Spaces around a name are removed."""

    model_config = ConfigDict(extra="forbid")

    name: NameText


class RoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role
