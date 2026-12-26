"""Which step templates a workspace can use."""

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import joinedload

from sample_hub_api.shared.db.step_templates import StepTemplate, TemplateStep


def select_step_templates(workspace_id: UUID) -> Select[StepTemplate]:
    """Those of the workspace with their steps. Call `unique()` on the result.

    One statement, so that nobody can change a template between reading its steps and what they wait
    for. Otherwise a series could silently lose a requirement.
    """
    return (
        select(StepTemplate)
        .where(StepTemplate.workspace_id == workspace_id)
        .options(joinedload(StepTemplate.steps).joinedload(TemplateStep.requirements))
        .order_by(StepTemplate.id)
        .execution_options(populate_existing=True)
    )
