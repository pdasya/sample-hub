"""Two people who change the templates of one workspace at the same moment."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from uuid import UUID

import pytest
from sqlalchemy import URL, delete, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.steps import service
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.step_templates import StepTemplate
from sample_hub_api.shared.db.steps import DoneOn, StepType
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from tests.factories import make_account, make_shared_workspace


@pytest.fixture
async def engine(database_url: URL, owner_url: URL) -> AsyncIterator[AsyncEngine]:
    """For people with a connection each. Their rows are committed, and removed afterwards."""
    engine = create_async_engine(database_url, poolclass=NullPool, hide_parameters=True)
    yield engine
    # The API may delete neither events nor workspaces.
    owner_engine = create_async_engine(owner_url, poolclass=NullPool, hide_parameters=True)
    async with AsyncSession(owner_engine) as session:
        for table in (Event, WorkspaceMember, Workspace, Account):
            await session.execute(delete(table))
        await session.commit()
    await owner_engine.dispose()
    await engine.dispose()


@pytest.fixture
async def ids(engine: AsyncEngine) -> tuple[UUID, UUID, UUID]:
    """A person, their workspace and a step type."""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        person = await make_account(session)
        workspace = await make_shared_workspace(session, {person: Role.OWNER})
        type_id = (await session.scalars(select(StepType.id).order_by(StepType.id))).first()
        await session.commit()
    assert type_id is not None
    return person.id, workspace.id, type_id


def plan(name: str, type_id: UUID, *, is_default: bool = False) -> service.TemplatePlan:
    step = service.PlannedTemplateStep(
        step_type_id=type_id,
        name=name,
        done_on=DoneOn.SAMPLE,
        is_optional=False,
        is_extra=False,
        required_steps=[],
    )
    return service.TemplatePlan(name, is_default, [step])


async def results_of(
    engine: AsyncEngine, *actions: Callable[[AsyncSession], Awaitable[object]]
) -> list[str]:
    async def run(action: Callable[[AsyncSession], Awaitable[object]]) -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await action(session)
            except (service.EditConflictError, service.TemplateNotFoundError):
                return "refused"
        return "saved"

    return sorted(await asyncio.gather(*(run(action) for action in actions)))


async def test_only_one_of_two_simultaneous_changes_is_saved(
    engine: AsyncEngine, ids: tuple[UUID, UUID, UUID]
) -> None:
    person_id, workspace_id, type_id = ids
    async with AsyncSession(engine, expire_on_commit=False) as session:
        template_id = await service.create_template(
            session, person_id, workspace_id, plan("Invented", type_id)
        )

    def change(name: str) -> Callable[[AsyncSession], Awaitable[object]]:
        return lambda session: service.change_template(
            session, person_id, workspace_id, template_id, plan(name, type_id), version=1
        )

    results = await results_of(engine, change("First"), change("Second"))

    assert results == ["refused", "saved"]
    async with AsyncSession(engine) as session:
        template = await service.get_template(session, workspace_id, template_id)
        assert (template.version, [step.name for step in template.steps]) == (2, [template.name])


async def test_a_default_chosen_at_the_same_moment_is_a_conflict(
    engine: AsyncEngine, ids: tuple[UUID, UUID, UUID]
) -> None:
    person_id, workspace_id, type_id = ids

    async def create_default() -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await service.create_template(
                session, person_id, workspace_id, plan("Second", type_id, is_default=True)
            )

    async with AsyncSession(engine, expire_on_commit=False) as first:
        await first.execute(
            update(StepTemplate)
            .where(StepTemplate.workspace_id == workspace_id)
            .values(is_default=False)
        )
        first.add(StepTemplate(workspace_id=workspace_id, name="First", is_default=True))
        await first.flush()
        creation = asyncio.create_task(create_default())
        done, _ = await asyncio.wait({creation}, timeout=0.5)
        await first.commit()

    assert not done  # it waited for the old default
    with pytest.raises(service.EditConflictError):
        await creation
    async with AsyncSession(engine) as session:
        templates = await service.list_templates(session, workspace_id)
    assert [template.name for template in templates if template.is_default] == ["First"]
    assert len(templates) == 3
