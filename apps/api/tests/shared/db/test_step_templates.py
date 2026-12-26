"""The rules of step templates that the database keeps, and what the migrations put there."""

from collections.abc import AsyncIterator, Sequence
from typing import Any

import pytest
from sqlalchemy import URL, delete, func, select
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.shared.db.step_templates import (
    StepTemplate,
    TemplateRequirement,
    TemplateStep,
)
from sample_hub_api.shared.db.steps import DoneOn, StepType


@pytest.fixture
async def owner_session(owner_url: URL) -> AsyncIterator[AsyncSession]:
    """The API cannot write ready templates, so the rules are tried as the owner of the tables."""
    engine = create_async_engine(owner_url, poolclass=NullPool, hide_parameters=True)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    await engine.dispose()


async def _make_template(session: AsyncSession, **values: Any) -> StepTemplate:
    template = StepTemplate(**{"code": "invented", "name": "Invented", **values})
    session.add(template)
    await session.flush()
    return template


async def _make_step(session: AsyncSession, template: StepTemplate, **values: Any) -> TemplateStep:
    type_id = await session.scalar(select(StepType.id).where(StepType.code == "hall"))
    defaults = {"step_type_id": type_id, "name": "Hall", "done_on": DoneOn.CRYSTAL, "position": 0}
    step = TemplateStep(step_template_id=template.id, **{**defaults, **values})
    session.add(step)
    await session.flush()
    return step


async def test_no_step_of_a_template_waits_for_itself_through_others(
    session: AsyncSession,
) -> None:
    waits_for: dict[object, set[object]] = {
        step_id: set() for step_id in await session.scalars(select(TemplateStep.id))
    }
    for requirement in await session.scalars(select(TemplateRequirement)):
        waits_for[requirement.step_id].add(requirement.required_step_id)

    while free := [step_id for step_id, required in waits_for.items() if not required]:
        for step_id in free:
            del waits_for[step_id]
        for required in waits_for.values():
            required.difference_update(free)

    assert waits_for == {}


async def test_no_usual_step_waits_for_an_extra_one(session: AsyncSession) -> None:
    """A new series without the extra step would silently lose the requirement."""
    steps = {step.id: step for step in await session.scalars(select(TemplateStep))}
    requirements: Sequence[TemplateRequirement] = (
        await session.scalars(select(TemplateRequirement))
    ).all()

    assert requirements
    assert not [
        item
        for item in requirements
        if steps[item.required_step_id].is_extra and not steps[item.step_id].is_extra
    ]


async def test_api_cannot_add_ready_templates(session: AsyncSession) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await _make_template(session)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"code": "crystals"}, "step_templates_code_key"),
        ({"code": "Not a code"}, "step_templates_code_check"),
        ({"name": ""}, "step_templates_name_check"),
        ({"is_default": True}, "step_templates_default_key"),
        ({"name": "CRYSTALS"}, "step_templates_name_key"),
        ({"code": None}, "step_templates_ready_check"),
    ],
)
async def test_wrong_templates_are_refused(
    owner_session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        await _make_template(owner_session, **values)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"name": ""}, "template_steps_name_check"),
        ({"name": "HALL"}, "template_steps_name_key"),
        ({"name": "Second", "done_on": "ingot"}, "template_steps_done_on_check"),
        ({"name": "Second", "is_extra": True}, "template_steps_extra_key"),
    ],
)
async def test_wrong_steps_are_refused(
    owner_session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    template = await _make_template(owner_session)
    await _make_step(owner_session, template, is_extra=True)

    with pytest.raises(IntegrityError, match=constraint):
        await _make_step(owner_session, template, **values)


async def test_a_step_waits_only_for_another_one_of_its_template(
    owner_session: AsyncSession,
) -> None:
    template = await _make_template(owner_session)
    step = await _make_step(owner_session, template)
    other = await _make_step(owner_session, template, name="Second")
    foreign = await _make_step(
        owner_session, await _make_template(owner_session, code="other", name="Other")
    )

    async def require(required: TemplateStep, *, of: TemplateStep = step) -> None:
        async with owner_session.begin_nested():
            owner_session.add(
                TemplateRequirement(
                    step_template_id=template.id, step_id=of.id, required_step_id=required.id
                )
            )

    await require(other)
    with pytest.raises(IntegrityError, match="step_id_required_step_id_key"):
        await require(other)
    with pytest.raises(IntegrityError, match="requirements_step_id_step_template_id_fkey"):
        await require(other, of=foreign)
    with pytest.raises(IntegrityError, match="not_itself"):
        await require(step)
    with pytest.raises(IntegrityError, match="required_step_id_step_template_id_fkey"):
        await require(foreign)


async def test_type_of_a_template_step_cannot_be_deleted(owner_session: AsyncSession) -> None:
    with pytest.raises(IntegrityError, match="template_steps_step_type_id_fkey"):
        await owner_session.execute(delete(StepType).where(StepType.code == "hall"))


async def test_ready_templates_use_only_built_in_types(session: AsyncSession) -> None:
    """Every workspace gets a copy."""
    query = select(TemplateStep.id).join(StepType).where(StepType.workspace_id.is_not(None))

    assert (await session.scalars(query)).all() == []


async def test_deleting_a_template_deletes_its_steps(owner_session: AsyncSession) -> None:
    template = await _make_template(owner_session)
    await _make_step(owner_session, template)

    await owner_session.delete(template)
    await owner_session.flush()

    count = select(func.count()).where(TemplateStep.step_template_id == template.id)
    assert await owner_session.scalar(count) == 0
