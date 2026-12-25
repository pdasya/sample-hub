"""Responses about workspaces."""

from uuid import UUID

from pydantic import ConfigDict

from sample_hub_api.shared.schemas import ResponseModel


class WorkspaceSummary(ResponseModel):
    """A personal workspace has no name of its own: the web app names it in its language."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_personal: bool
