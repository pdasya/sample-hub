"""The invented series hold every case that screens and calculations have to deal with."""

from collections import Counter

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.app.add_invented_series import (
    COLLEAGUE_EMAIL,
    OWNER_EMAIL,
    PASSWORD,
    InventedSeries,
    add_invented_series,
    check_is_local,
)
from sample_hub_api.shared.auth.passwords import check_password
from sample_hub_api.shared.db.accounts import Account, AccountPassword
from sample_hub_api.shared.db.attempts import Attempt
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.db.pieces import Piece
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    SampleTag,
    Series,
    SeriesParameter,
    Synthesis,
)
from sample_hub_api.shared.db.steps import SeriesStep, SkippedStep, StepType
from sample_hub_api.shared.db.workspaces import Workspace
from sample_hub_api.shared.formula import check_formula
from tests.factories import make_account


@pytest.fixture
async def invented(session: AsyncSession) -> InventedSeries:
    return await add_invented_series(session)


async def _attempts(
    session: AsyncSession, series: Series, code: str, sample: str
) -> list[tuple[str, str, bool]]:
    """The piece, the state and whether it is history, in the order in which they were added."""
    query = (
        select(Piece.label, Attempt.state, Attempt.is_in_history)
        .join(Sample, Sample.id == Attempt.sample_id)
        .join(Piece, Piece.id == Attempt.piece_id)
        .join(SeriesStep, SeriesStep.id == Attempt.series_step_id)
        .join(StepType, StepType.id == SeriesStep.step_type_id)
        .where(Sample.series_id == series.id, Sample.label == sample, StepType.code == code)
        .order_by(Attempt.id)
    )
    return [(row[0], row[1], row[2]) for row in await session.execute(query)]


async def test_crystals_are_100_samples_from_20_syntheses(
    session: AsyncSession, invented: InventedSeries
) -> None:
    series_id = invented.crystals.id
    per_synthesis = (
        await session.scalars(
            select(func.count())
            .select_from(Sample)
            .where(Sample.series_id == series_id)
            .group_by(Sample.synthesis_id)
        )
    ).all()
    assert per_synthesis == [5] * 20

    values = dict(
        (
            await session.execute(
                select(SeriesParameter.name, func.count(SampleParameterValue.value.distinct()))
                .join(SampleParameterValue, SampleParameterValue.parameter_id == SeriesParameter.id)
                .where(SeriesParameter.series_id == series_id)
                .group_by(SeriesParameter.name)
            )
        ).all()
    )
    assert values == {"x": 20, "T_ann": 5}

    crystals = (
        await session.scalars(
            select(func.count()).where(Piece.series_id == series_id).group_by(Piece.sample_id)
        )
    ).all()
    # The samples of the first 15 syntheses. One crystal has moved, so one sample has 3 instead of 2
    # and another 2 instead of 3.
    assert len(crystals) == 75
    assert min(crystals) == 2


async def test_sintered_samples_have_bars_and_discs_cut_from_a_pellet(
    session: AsyncSession, invented: InventedSeries
) -> None:
    kinds = await session.scalars(select(Piece.kind).where(Piece.series_id == invented.sintered.id))
    assert Counter(kinds) == {"pellet": 7, "bar": 3, "disc": 3}


async def test_every_step_state_occurs(session: AsyncSession, invented: InventedSeries) -> None:
    states = (
        await session.execute(
            select(StepType.code, Attempt.state)
            .join(SeriesStep, SeriesStep.id == Attempt.series_step_id)
            .join(StepType, StepType.id == SeriesStep.step_type_id)
            .where(Attempt.series_id == invented.crystals.id)
            .distinct()
        )
    ).all()
    found = {(code, state) for code, state in states}
    every = {"in_progress", "done", "redo"}
    for code in ("weighing", "xrd", "annealing", "seebeck_resistivity"):
        assert {state for step, state in found if step == code} == every

    # To do: no attempt. Skipped: a row of its own.
    without_weighing = (
        select(Synthesis.label)
        .where(Synthesis.series_id == invented.crystals.id)
        .where(~select(Attempt.id).where(Attempt.synthesis_id == Synthesis.id).exists())
    )
    assert (await session.scalars(without_weighing)).all() == ["INVENTED-SYN-20"]
    skipped = select(func.count()).where(SkippedStep.series_id == invented.crystals.id)
    assert await session.scalar(skipped) == 6
    hidden = await session.scalars(
        select(func.count(Attempt.id))
        .join(SeriesStep, SeriesStep.id == Attempt.series_step_id)
        .where(SeriesStep.is_hidden)
    )
    assert hidden.one() == 5


async def test_repeated_attempts_stay_in_order(
    session: AsyncSession, invented: InventedSeries
) -> None:
    crystals, sintered = invented.crystals, invented.sintered
    measurement = "seebeck_resistivity"

    assert await _attempts(session, crystals, measurement, "INVENTED-032") == [
        ("INVENTED-032-C1", "redo", False),
        ("INVENTED-032-C1", "done", False),
    ]
    assert await _attempts(session, crystals, measurement, "INVENTED-035") == [
        ("INVENTED-035-C1", "redo", False),
        ("INVENTED-035-C1", "in_progress", False),
    ]
    # Annealed and measured, then annealed again.
    assert await _attempts(session, crystals, "annealing", "INVENTED-036") == [
        ("INVENTED-036-C1", "done", True),
        ("INVENTED-036-C1", "done", False),
    ]
    assert await _attempts(session, crystals, measurement, "INVENTED-036") == [
        ("INVENTED-036-C1", "done", True)
    ]
    # A crystal that was moved here with its attempts.
    assert await _attempts(session, crystals, "annealing", "INVENTED-039") == [
        ("INVENTED-040-C2", "done", True),
        ("INVENTED-040-C2", "done", False),
    ]
    assert await _attempts(session, sintered, "sintering", "INVENTED-SPS-02") == [
        ("INVENTED-SPS-02-T1", "done", True),
        ("INVENTED-SPS-02-T2", "done", False),
    ]


async def test_some_samples_are_dropped(session: AsyncSession, invented: InventedSeries) -> None:
    dropped = await session.scalars(
        select(Sample.label).where(Sample.drop_reason.is_not(None)).order_by(Sample.id)
    )
    assert dropped.all() == ["INVENTED-015", "INVENTED-047", "INVENTED-100", "INVENTED-SPS-06"]


async def test_everything_is_marked_as_invented(
    session: AsyncSession, invented: InventedSeries
) -> None:
    names = [invented.workspace.name or "", invented.crystals.name, invented.sintered.name]
    for column in (Synthesis.label, Sample.label, Piece.label, Attempt.redo_reason):
        names += [name for name in await session.scalars(select(column)) if name is not None]
    assert [name for name in names if not name.lower().startswith("invented")] == []

    tagged = select(func.count()).select_from(SampleTag).where(SampleTag.name == "invented")
    assert await session.scalar(tagged) == 108


async def test_formulas_can_be_read(session: AsyncSession, invented: InventedSeries) -> None:
    formulas = [invented.crystals.formula, invented.sintered.formula]
    formulas += (await session.scalars(select(Sample.composition).distinct())).all()
    assert len(formulas) == 2 + 20 + 4
    for formula in formulas:
        assert formula
        check_formula(formula)


async def test_every_batch_is_one_event_with_its_samples(
    session: AsyncSession, invented: InventedSeries
) -> None:
    events = (
        await session.scalars(
            select(Event).where(Event.action == "series.filled").order_by(Event.id)
        )
    ).all()
    # One for the steps of each series and one for each synthesis.
    assert Counter(len(event.sample_ids) for event in events) == {0: 2, 5: 20, 2: 4}
    assert {event.actor_id for event in events} == {invented.owner.id}

    kinds = Counter(change["kind"] for event in events for change in event.changes)
    for table, kind in ((Attempt, "attempt"), (Piece, "piece"), (Sample, "sample")):
        assert kinds[kind] == await session.scalar(select(func.count()).select_from(table))


async def test_both_people_can_sign_in(session: AsyncSession, invented: InventedSeries) -> None:
    for account, email in ((invented.owner, OWNER_EMAIL), (invented.colleague, COLLEAGUE_EMAIL)):
        assert account.email == email
        password_hash = await session.scalar(
            select(AccountPassword.password_hash).where(AccountPassword.account_id == account.id)
        )
        assert await check_password(PASSWORD, password_hash)


async def test_second_run_adds_another_workspace_for_the_same_people(
    session: AsyncSession,
) -> None:
    person = await make_account(session, email="Person@example.com")

    first = await add_invented_series(session)
    second = await add_invented_series(session)

    assert first.owner.id == second.owner.id == person.id
    assert first.workspace.id != second.workspace.id
    assert await session.scalar(select(func.count()).select_from(Account)) == 2
    shared = select(func.count()).where(Workspace.name == "Invented Group")
    assert await session.scalar(shared) == 2


def test_refuses_a_database_that_is_not_local() -> None:
    check_is_local("postgresql+psycopg://invented:invented-secret@localhost:5432/hub")

    with pytest.raises(SystemExit, match=r"hub\.example\.com") as error:
        check_is_local("postgresql+psycopg://invented:invented-secret@hub.example.com/hub")
    assert "invented-secret" not in str(error.value)
