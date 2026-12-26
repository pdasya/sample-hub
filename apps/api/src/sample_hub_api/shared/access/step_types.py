"""Which step types a workspace can use."""

from uuid import UUID

from sqlalchemy import ColumnElement, or_

from sample_hub_api.shared.db.steps import StepType


def is_usable_in(workspace_id: UUID) -> ColumnElement[bool]:
    """The built-in types and those of the workspace.

    The database does not refuse a step with a type of another workspace, so every service that
    adds one filters with this.
    """
    return or_(StepType.workspace_id.is_(None), StepType.workspace_id == workspace_id)
