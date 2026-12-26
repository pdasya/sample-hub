"""The step templates that a new workspace starts with."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.step_templates import StepTemplate
from sample_hub_api.shared.events import Change


async def describe_copied_templates(session: AsyncSession, workspace_id: UUID) -> list[Change]:
    """For the event of a new workspace, after `flush()`: the database has put copies of the ready
    templates into it. Their steps are not repeated here.
    """
    templates = await session.execute(
        select(StepTemplate.id, StepTemplate.name, StepTemplate.is_default)
        .where(StepTemplate.workspace_id == workspace_id)
        .order_by(StepTemplate.id)
    )
    return [
        Change(
            kind="step_template",
            id=template_id,
            old=None,
            new={"workspace_id": workspace_id, "name": name, "is_default": is_default},
        )
        for template_id, name, is_default in templates
    ]
