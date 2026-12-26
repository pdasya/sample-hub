"""Step templates of a workspace."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.access.step_templates import select_step_templates
from sample_hub_api.shared.access.step_types import is_usable_in
from sample_hub_api.shared.db.step_templates import (
    StepTemplate,
    TemplateRequirement,
    TemplateStep,
)
from sample_hub_api.shared.db.steps import DoneOn, StepType
from sample_hub_api.shared.events import Change, record_event


class TemplateNotFoundError(Exception):
    """Also if the template is in another workspace."""


class EditConflictError(Exception):
    """Someone else changed the template, or chose another default, after it was loaded."""


class NameTakenError(Exception):
    """The workspace has another template with this name."""


class UnknownStepTypesError(Exception):
    """`indexes` says which steps have a type that the workspace cannot use."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


class RepeatedStepsError(Exception):
    """`indexes` says which steps have the name of an earlier one."""

    def __init__(self, indexes: Sequence[int]) -> None:
        super().__init__(indexes)
        self.indexes = indexes


@dataclass(frozen=True, slots=True)
class PlannedStep:
    """`required_steps` are places in the list of steps, counted from 0."""

    step_type_id: UUID
    name: str
    done_on: DoneOn
    is_optional: bool
    is_extra: bool
    required_steps: Collection[int]

    def state(self) -> dict[str, object]:
        return {
            "step_type_id": str(self.step_type_id),
            "name": self.name,
            "done_on": self.done_on.value,
            "is_optional": self.is_optional,
            "is_extra": self.is_extra,
            "required_steps": sorted(self.required_steps),
        }


@dataclass(frozen=True, slots=True)
class TemplatePlan:
    """Everything that a person can choose in a template."""

    name: str
    is_default: bool
    steps: Sequence[PlannedStep]

    def state(self) -> dict[str, object]:
        return {
            "name": self.name,
            "is_default": self.is_default,
            "steps": [step.state() for step in self.steps],
        }


async def list_templates(session: AsyncSession, workspace_id: UUID) -> Sequence[StepTemplate]:
    return (await session.scalars(select_step_templates(workspace_id))).unique().all()


async def get_template(
    session: AsyncSession, workspace_id: UUID, template_id: UUID
) -> StepTemplate:
    query = select_step_templates(workspace_id).where(StepTemplate.id == template_id)
    template = (await session.scalars(query)).unique().one_or_none()
    if template is None:
        raise TemplateNotFoundError
    return template


async def create_template(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, plan: TemplatePlan
) -> UUID:
    await _check_steps(session, workspace_id, plan.steps)
    changes = await _take_default(session, workspace_id) if plan.is_default else []
    template = StepTemplate(workspace_id=workspace_id, name=plan.name, is_default=plan.is_default)
    session.add(template)
    await _flush(session)
    await _insert_steps(session, template.id, plan.steps)
    created = Change(
        kind="step_template",
        id=template.id,
        old=None,
        new={"workspace_id": workspace_id, **plan.state()},
    )
    record_event(
        session, actor_id=actor_id, action="step_template.created", changes=[created, *changes]
    )
    await session.commit()
    return template.id


async def change_template(
    session: AsyncSession,
    actor_id: UUID,
    workspace_id: UUID,
    template_id: UUID,
    plan: TemplatePlan,
    *,
    version: int,
) -> None:
    """Replaces everything in it. Series that started with it keep their steps."""
    template = await _lock_template(session, workspace_id, template_id, version)
    old, new = _plan_of(template).state(), plan.state()
    changed = [field for field in new if old[field] != new[field]]
    if not changed:
        return
    await _check_steps(session, workspace_id, plan.steps)
    changes = []
    if plan.is_default and not template.is_default:
        changes = await _take_default(session, workspace_id)
    template.name = plan.name
    template.is_default = plan.is_default
    template.updated_at = func.now()  # raises the version also if only the steps change
    await _flush(session)
    if "steps" in changed:
        await session.execute(
            delete(TemplateStep)
            .where(TemplateStep.step_template_id == template_id)
            .execution_options(synchronize_session=False)
        )
        await _insert_steps(session, template_id, plan.steps)
    change = Change(
        kind="step_template",
        id=template_id,
        old={field: old[field] for field in changed},
        new={field: new[field] for field in changed},
    )
    record_event(
        session, actor_id=actor_id, action="step_template.changed", changes=[change, *changes]
    )
    await session.commit()


async def delete_template(
    session: AsyncSession, actor_id: UUID, workspace_id: UUID, template_id: UUID, *, version: int
) -> None:
    """Series that started with it keep their steps."""
    template = await _lock_template(session, workspace_id, template_id, version)
    change = Change(
        kind="step_template",
        id=template_id,
        old={"workspace_id": workspace_id, **_plan_of(template).state()},
        new=None,
    )
    await session.execute(
        delete(StepTemplate)
        .where(StepTemplate.id == template_id)
        .execution_options(synchronize_session=False)
    )
    record_event(session, actor_id=actor_id, action="step_template.deleted", changes=[change])
    await session.commit()


async def _lock_template(
    session: AsyncSession, workspace_id: UUID, template_id: UUID, version: int
) -> StepTemplate:
    query = (
        select_step_templates(workspace_id)
        .where(StepTemplate.id == template_id)
        .with_for_update(of=StepTemplate)
    )
    template = (await session.scalars(query)).unique().one_or_none()
    if template is None:
        raise TemplateNotFoundError
    # After waiting for someone else's change the steps are still the old ones, but then the
    # version is the new one.
    if template.version != version:
        raise EditConflictError
    return template


def _plan_of(template: StepTemplate) -> TemplatePlan:
    places = {step.id: place for place, step in enumerate(template.steps)}
    return TemplatePlan(
        name=template.name,
        is_default=template.is_default,
        steps=[
            PlannedStep(
                step_type_id=step.step_type_id,
                name=step.name,
                done_on=DoneOn(step.done_on),
                is_optional=step.is_optional,
                is_extra=step.is_extra,
                required_steps=[places[item.required_step_id] for item in step.requirements],
            )
            for step in template.steps
        ],
    )


async def _check_steps(
    session: AsyncSession, workspace_id: UUID, steps: Sequence[PlannedStep]
) -> None:
    type_ids = {step.step_type_id for step in steps}
    usable = set(
        await session.scalars(
            select(StepType.id).where(StepType.id.in_(type_ids), is_usable_in(workspace_id))
        )
    )
    unknown = [index for index, step in enumerate(steps) if step.step_type_id not in usable]
    if unknown:
        raise UnknownStepTypesError(unknown)
    # The database says which names are the same, because its index decides about them.
    names = (await session.execute(select(*(func.lower(step.name) for step in steps)))).one()
    repeated = [index for index, name in enumerate(names) if name in names[:index]]
    if repeated:
        raise RepeatedStepsError(repeated)


async def _take_default(session: AsyncSession, workspace_id: UUID) -> list[Change]:
    """At most one template of a workspace is the default one."""
    previous = await session.scalar(
        select(StepTemplate)
        .where(StepTemplate.workspace_id == workspace_id, StepTemplate.is_default)
        .with_for_update()
    )
    if previous is None:
        return []
    previous.is_default = False
    await session.flush()
    return [
        Change(
            kind="step_template",
            id=previous.id,
            old={"is_default": True},
            new={"is_default": False},
        )
    ]


async def _insert_steps(
    session: AsyncSession, template_id: UUID, steps: Sequence[PlannedStep]
) -> None:
    rows = [
        TemplateStep(
            step_template_id=template_id,
            step_type_id=step.step_type_id,
            name=step.name,
            done_on=step.done_on,
            position=position,
            is_optional=step.is_optional,
            is_extra=step.is_extra,
        )
        for position, step in enumerate(steps)
    ]
    session.add_all(rows)
    await session.flush()
    session.add_all(
        TemplateRequirement(
            step_template_id=template_id, step_id=row.id, required_step_id=rows[place].id
        )
        for row, step in zip(rows, steps, strict=True)
        for place in sorted(step.required_steps)
    )
    await session.flush()


async def _flush(session: AsyncSession) -> None:
    """Saves the row of a template, whose name or place as the default can be taken."""
    try:
        await session.flush()
    except IntegrityError as error:
        await session.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == "step_templates_name_key":
            raise NameTakenError from error
        if constraint == "step_templates_default_key":
            raise EditConflictError from error
        raise
