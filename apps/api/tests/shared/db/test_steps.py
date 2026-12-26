"""The rules of step types and of the steps of a series that the database keeps."""

from typing import Any

import pytest
from sqlalchemy import URL, func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.pieces import PieceKind
from sample_hub_api.shared.db.quantities import Unit
from sample_hub_api.shared.db.samples import Series
from sample_hub_api.shared.db.steps import (
    DoneOn,
    SeriesStep,
    SkippedStep,
    StepKind,
    StepRequirement,
    StepResult,
    StepType,
)
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.quantities import find_unit
from tests.factories import (
    make_account,
    make_attempt,
    make_personal_workspace,
    make_piece,
    make_sample,
    make_series,
    make_shared_workspace,
    make_step,
)


@pytest.fixture
async def owner(session: AsyncSession) -> Account:
    return await make_account(session)


@pytest.fixture
async def workspace(session: AsyncSession, owner: Account) -> Workspace:
    return await make_personal_workspace(session, owner)


@pytest.fixture
async def series(session: AsyncSession, workspace: Workspace, owner: Account) -> Series:
    return await make_series(session, workspace, owner)


async def _add_type(session: AsyncSession, workspace: Workspace, **values: Any) -> StepType:
    defaults = {
        "workspace_id": workspace.id,
        "name": "Invented polishing",
        "kind": StepKind.PREPARATION,
        "result": StepResult.CHECK,
        "done_on": DoneOn.CRYSTAL,
    }
    step_type = StepType(**{**defaults, **values})
    session.add(step_type)
    await session.flush()
    return step_type


async def test_new_step_type_is_only_a_record(
    session: AsyncSession, workspace: Workspace, series: Series
) -> None:
    """With the rights of the API, so neither a migration nor a release is needed."""
    polishing = await _add_type(session, workspace)
    step = await make_step(session, series, step_type_id=polishing.id)
    crystal = await make_piece(session, await make_sample(session, series))

    attempt = await make_attempt(session, step, crystal)

    assert (polishing.code, attempt.series_step_id) == (None, step.id)


async def test_built_in_types_say_what_they_need_to_be_done(session: AsyncSession) -> None:
    types = {
        code: (kind, result, unit)
        for code, kind, result, unit in await session.execute(
            select(StepType.code, StepType.kind, StepType.result, Unit.symbol).outerjoin(
                Unit, Unit.id == StepType.unit_id
            )
        )
    }

    without_file = {code: result for code, (kind, result, _) in types.items() if result != "file"}
    assert without_file == {
        "weighing": "masses",
        "synthesis": "check",
        "annealing": "check",
        "sintering": "check",
        "cutting": "check",
        "density": "number",
    }
    assert types["density"] == ("measurement", "number", "g/cm³")
    assert {kind for kind, result, _ in types.values() if result == "file"} == {"measurement"}


async def test_api_cannot_add_a_type_for_every_workspace(
    session: AsyncSession, workspace: Workspace
) -> None:
    with pytest.raises(IntegrityError, match="step_types_built_in_check"):
        async with session.begin_nested():
            await _add_type(session, workspace, workspace_id=None)
    with pytest.raises(ProgrammingError, match="permission denied"):
        await _add_type(session, workspace, workspace_id=None, code="invented")


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"name": ""}, "name"),
        ({"kind": "invented"}, "kind"),
        ({"result": "invented"}, "result"),
        ({"result": StepResult.NUMBER}, "unit"),
        ({"done_on": "ingot"}, "done_on"),
    ],
)
async def test_database_refuses_a_wrong_type(
    session: AsyncSession, workspace: Workspace, values: dict[str, Any], constraint: str
) -> None:
    with pytest.raises(IntegrityError, match=f"step_types_{constraint}_check"):
        await _add_type(session, workspace, **values)


@pytest.mark.parametrize(
    ("code", "constraint"),
    [("annealing", "step_types_code_key"), ("Two words", "step_types_code_check")],
)
async def test_built_in_type_has_a_code_of_its_own(
    owner_url: URL, code: str, constraint: str
) -> None:
    """As the owner of the tables, like a migration."""
    engine = create_async_engine(owner_url, poolclass=NullPool)
    try:
        with pytest.raises(IntegrityError, match=constraint):
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO step_types (code, name, kind, result, done_on)"
                        " VALUES (:code, 'Invented', 'preparation', 'check', 'sample')"
                    ),
                    {"code": code},
                )
    finally:
        await engine.dispose()


async def test_only_a_number_has_a_unit(session: AsyncSession, workspace: Workspace) -> None:
    unit = await find_unit(session, "density", "g/cm³")
    await _add_type(session, workspace, result=StepResult.NUMBER, unit_id=unit.id)

    with pytest.raises(IntegrityError, match="step_types_unit_check"):
        await _add_type(session, workspace, name="Another", unit_id=unit.id)


async def test_type_name_is_unique_in_a_workspace(
    session: AsyncSession, workspace: Workspace
) -> None:
    await _add_type(session, workspace)
    await _add_type(session, await make_shared_workspace(session, {}))

    with pytest.raises(IntegrityError, match="step_types_name_key"):
        await _add_type(session, workspace, name="INVENTED POLISHING")


async def test_every_kind_of_piece_can_have_steps(session: AsyncSession, series: Series) -> None:
    assert {*PieceKind} == {*DoneOn} - {DoneOn.SYNTHESIS, DoneOn.SAMPLE}
    for done_on in DoneOn:
        await make_step(session, series, done_on=done_on)


@pytest.mark.parametrize(
    ("values", "constraint"), [({"name": " XRD"}, "name"), ({"done_on": "ingot"}, "done_on")]
)
async def test_database_refuses_a_wrong_step(
    session: AsyncSession, series: Series, values: dict[str, Any], constraint: str
) -> None:
    with pytest.raises(IntegrityError, match=f"series_steps_{constraint}_check"):
        await make_step(session, series, **values)


async def test_visible_steps_of_a_series_have_different_names(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series
) -> None:
    await make_step(session, series, name="XRD", is_hidden=True)
    await make_step(session, series, name="XRD")
    await make_step(session, await make_series(session, workspace, owner), name="XRD")

    with pytest.raises(IntegrityError, match="series_steps_name_key"):
        await make_step(session, series, name="xrd")


async def _require(session: AsyncSession, step: SeriesStep, required: SeriesStep) -> None:
    session.add(
        StepRequirement(series_id=step.series_id, step_id=step.id, required_step_id=required.id)
    )
    await session.flush()


async def test_requirements_stay_within_a_series_and_go_with_a_step(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series
) -> None:
    synthesis = await make_step(session, series, "synthesis")
    annealing = await make_step(session, series, "annealing")
    hall = await make_step(session, series, "hall")
    elsewhere = await make_step(session, await make_series(session, workspace, owner))
    await _require(session, annealing, synthesis)
    await _require(session, hall, annealing)
    await _require(session, hall, synthesis)

    for step, required, constraint in (
        (annealing, synthesis, "step_requirements_step_id_required_step_id_key"),
        (annealing, annealing, "step_requirements_not_itself_check"),
        (annealing, elsewhere, "step_requirements_required_step_id_series_id_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await _require(session, step, required)

    await session.delete(annealing)
    await session.flush()

    left = await session.execute(select(StepRequirement.step_id, StepRequirement.required_step_id))
    assert [tuple(row) for row in left] == [(hall.id, synthesis.id)]


async def test_skipped_step_belongs_to_the_series_of_its_sample(
    session: AsyncSession, workspace: Workspace, owner: Account, series: Series
) -> None:
    sample = await make_sample(session, series)
    step = await make_step(session, series)
    elsewhere = await make_step(session, await make_series(session, workspace, owner))

    async def skip(skipped: SeriesStep) -> None:
        session.add(
            SkippedStep(series_id=series.id, sample_id=sample.id, series_step_id=skipped.id)
        )
        await session.flush()

    await skip(step)
    for skipped, constraint in (
        (step, "skipped_steps_sample_id_series_step_id_key"),
        (elsewhere, "skipped_steps_series_step_id_series_id_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await skip(skipped)

    with pytest.raises(IntegrityError, match="skipped_steps_series_step_id_series_id_fkey"):
        async with session.begin_nested():
            await session.delete(step)
    await session.execute(text("DELETE FROM skipped_steps"))
    assert await session.scalar(select(func.count(SkippedStep.id))) == 0


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE step_types SET result = result",
        "DELETE FROM step_types",
        "UPDATE series_steps SET series_id = series_id",
        "UPDATE series_steps SET step_type_id = step_type_id",
    ],
)
async def test_api_cannot_change_what_a_step_is(session: AsyncSession, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))


async def test_api_can_edit_a_step(session: AsyncSession, series: Series) -> None:
    step = await make_step(session, series)

    step.name, step.done_on, step.position = "Invented", DoneOn.SAMPLE, 7
    step.is_optional = step.is_hidden = True
    await session.flush()
