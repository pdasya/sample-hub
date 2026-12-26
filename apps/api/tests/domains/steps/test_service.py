"""Two people who change the templates of one workspace at the same moment."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from uuid import UUID

import pytest
from sqlalchemy import URL, delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.domains.steps import service
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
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
    step = service.PlannedStep(type_id, name, DoneOn.SAMPLE, False, False, [])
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


async def test_two_simultaneous_defaults_leave_one(
    engine: AsyncEngine, ids: tuple[UUID, UUID, UUID]
) -> None:
    person_id, workspace_id, type_id = ids

    def create(name: str) -> Callable[[AsyncSession], Awaitable[object]]:
        return lambda session: service.create_template(
            session, person_id, workspace_id, plan(name, type_id, is_default=True)
        )

    results = await results_of(engine, create("First"), create("Second"))

    async with AsyncSession(engine) as session:
        templates = await service.list_templates(session, workspace_id)
    # The second one is refused if it looked for the default before the first one was saved.
    assert len(templates) == 2 + results.count("saved")
    assert sum(template.is_default for template in templates) == 1
