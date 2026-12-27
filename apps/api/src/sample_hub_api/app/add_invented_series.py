"""Adds two invented series to a local database: `python -m sample_hub_api.app.add_invented_series`.

They are for looking at screens and for tests. Everything in them is made up. Table salt and
alumina were chosen because nobody would take them for samples of a real thermoelectric series.
Each run adds a new workspace with both series.

"Invented crystals" has 100 samples: 20 compositions, each from one batch, annealed at 5
temperatures. The batches have come differently far, see `_crystal_batch_work()` for the steps on a
whole batch and `_crystal_work()` for those on its crystals. "Invented sintered samples" has 8, see
`_plan_sintered_batch()` and `_sintered_work()`. These functions list the attempts in the order in
which they were made, so the status of a cell can be worked out from them by hand.
"""

import asyncio
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import Enum, auto

from sqlalchemy import func, inspect, make_url, select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.domains.series.samples import create_series
from sample_hub_api.domains.series.service import NewParameter, NewSeries
from sample_hub_api.domains.workspaces.service import create_workspace
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.auth.accounts import create_account
from sample_hub_api.shared.auth.passwords import hash_in_thread
from sample_hub_api.shared.db.accounts import Account, AccountPassword
from sample_hub_api.shared.db.attempts import Attempt, AttemptState
from sample_hub_api.shared.db.base import Base
from sample_hub_api.shared.db.engine import open_engine
from sample_hub_api.shared.db.pieces import Piece, PieceKind
from sample_hub_api.shared.db.samples import (
    Sample,
    SampleParameterValue,
    SampleTag,
    Series,
    SeriesParameter,
    Synthesis,
)
from sample_hub_api.shared.db.steps import (
    DoneOn,
    SeriesStep,
    SkippedStep,
    StepKind,
    StepRequirement,
    StepType,
)
from sample_hub_api.shared.db.workspaces import Workspace, WorkspaceMember
from sample_hub_api.shared.events import Change, record_event

# The same person as in scripts/add-local-account.sql.
OWNER_EMAIL = "person@example.com"
COLLEAGUE_EMAIL = "colleague@example.com"
PASSWORD = "invented-password"

# The password is public, so the accounts must not reach a server. `db` is the one of compose.yaml.
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}

_FIRST_DAY = datetime(2026, 9, 1, 8, tzinfo=UTC)

# What the database fills in. An event leaves it out.
_FILLED_IN = {"id", "created_at", "updated_at", "version", "cut_from_kind", "value_si"}


@dataclass(frozen=True, slots=True)
class InventedSeries:
    workspace: Workspace
    owner: Account
    # An editor of the workspace, who made the measurements.
    colleague: Account
    crystals: Series
    sintered: Series


class _Outcome(Enum):
    IN_PROGRESS = auto()
    DONE = auto()
    REDO = auto()
    # Done, but an earlier step was repeated since.
    HISTORY = auto()


@dataclass(frozen=True, slots=True)
class _Work:
    """One attempt. `piece` is the key of a piece in `_SamplePlan`, or None if there is none."""

    step: str
    outcome: _Outcome
    piece: str | None = None


@dataclass(frozen=True, slots=True)
class _Step:
    """A step of a built-in type, called `code` here too."""

    code: str
    requires: tuple[str, ...] = ()
    # Only where it differs from the type.
    done_on: DoneOn | None = None
    is_optional: bool = False
    is_hidden: bool = False


@dataclass(frozen=True, slots=True)
class _PiecePlan:
    label: str
    kind: PieceKind
    # The key of the pellet.
    cut_from: str | None = None


@dataclass(frozen=True, slots=True)
class _SamplePlan:
    label: str
    composition: str
    # In the order of the parameters of the series.
    values: tuple[Decimal, ...]
    pieces: Mapping[str, _PiecePlan]
    work: Sequence[_Work]
    skipped: tuple[str, ...] = ()
    drop_reason: str | None = None


@dataclass(frozen=True, slots=True)
class _BatchPlan:
    number: int
    label: str
    work: Sequence[_Work]
    samples: Sequence[_SamplePlan]


@dataclass(slots=True)
class _Filling:
    """What is needed to fill one series."""

    session: AsyncSession
    series: Series
    owner: Account
    colleague: Account
    parameters: Sequence[SeriesParameter]
    steps: dict[str, SeriesStep] = field(default_factory=dict)
    measurements: set[str] = field(default_factory=set)


_CRYSTAL_STEPS = [
    _Step("weighing"),
    _Step("synthesis", requires=("weighing",)),
    _Step("xrd", requires=("synthesis",), is_optional=True),
    _Step("annealing", requires=("synthesis",)),
    _Step("seebeck_resistivity", requires=("annealing",)),
    _Step("sem_edx", requires=("annealing",), is_hidden=True),
]

_SINTERED_STEPS = [
    _Step("weighing"),
    _Step("synthesis", requires=("weighing",)),
    _Step("xrd", requires=("synthesis",)),
    _Step("sintering", requires=("synthesis",)),
    _Step("density", requires=("sintering",)),
    _Step("cutting", requires=("density",)),
    _Step("seebeck_resistivity", requires=("cutting",), done_on=DoneOn.BAR),
    _Step("thermal", requires=("cutting", "density")),
    _Step("hall", requires=("cutting",), done_on=DoneOn.BAR, is_optional=True),
]

_REDO_REASONS = {
    "weighing": "Invented: some powder was spilled after weighing",
    "xrd": "Invented: the sample holder was tilted",
    "annealing": "Invented: the furnace switched off during the night",
    "seebeck_resistivity": "Invented: a contact came off while heating",
    "sintering": "Invented: the pellet cracked when it was taken out",
    "density": "Invented: the pellet was weighed wet",
}


async def add_invented_series(session: AsyncSession) -> InventedSeries:
    """Commits. A person who already has the address of an invented one takes their place."""
    owner = await _get_or_create_account(session, "Invented Person", OWNER_EMAIL)
    colleague = await _get_or_create_account(session, "Invented Colleague", COLLEAGUE_EMAIL)
    workspace = await create_workspace(session, owner.id, "Invented Group")
    await _add_editor(session, workspace, owner, colleague)
    crystals = await _fill_series(
        session,
        workspace,
        owner,
        colleague,
        name="Invented crystals",
        formula="Na1-xKxCl",
        parameters=[NewParameter("x", "number", "1"), NewParameter("T_ann", "temperature", "°C")],
        steps=_CRYSTAL_STEPS,
        batches=[_plan_crystal_batch(number) for number in range(1, 21)],
    )
    sintered = await _fill_series(
        session,
        workspace,
        owner,
        colleague,
        name="Invented sintered samples",
        formula="(1-x)Al2O3-xCr2O3",
        parameters=[NewParameter("x", "number", "1"), NewParameter("T_SPS", "temperature", "°C")],
        steps=_SINTERED_STEPS,
        batches=[_plan_sintered_batch(number) for number in range(1, 5)],
    )
    await session.commit()
    return InventedSeries(workspace, owner, colleague, crystals, sintered)


# The plan of the crystals


def _plan_crystal_batch(batch: int) -> _BatchPlan:
    x = Decimal("0.05") * (batch - 1)
    return _BatchPlan(
        number=batch,
        label=f"INVENTED-SYN-{batch:02}",
        work=_crystal_batch_work(batch),
        samples=[_plan_crystal_sample(batch, place, x) for place in range(1, 6)],
    )


def _plan_crystal_sample(batch: int, place: int, x: Decimal) -> _SamplePlan:
    """`place` is 1 to 5, one for each temperature."""
    number = (batch - 1) * 5 + place
    label = f"INVENTED-{number:03}"
    # Crystals are known only after the synthesis. Every sample has 2 to 4.
    count = 2 + number % 3 if batch <= 15 else 0
    pieces = {f"C{n}": _PiecePlan(f"{label}-C{n}", PieceKind.CRYSTAL) for n in range(1, count + 1)}
    if number == 39:
        # Annealed once more, at the temperature of this sample, so it moved here with its label.
        pieces["moved"] = _PiecePlan("INVENTED-040-C2", PieceKind.CRYSTAL)
    elif number == 40:
        del pieces["C2"]
    skipped: tuple[str, ...] = ()
    if batch == 14:
        skipped = ("xrd",)
    elif number == 21:
        skipped = ("seebeck_resistivity",)
    return _SamplePlan(
        label=label,
        composition=f"Na{1 - x}K{x}Cl" if x else "NaCl",
        values=(x, Decimal(350 + 50 * place)),
        pieces=pieces,
        work=_crystal_work(batch, place, list(pieces)),
        skipped=skipped,
        drop_reason={
            15: "Invented: lost after the measurement",
            47: "Invented: all crystals cracked after annealing",
            100: "Invented: this composition is not needed any more",
        }.get(number),
    )


def _crystal_batch_work(batch: int) -> list[_Work]:
    """Weighing: 1 to 17 done, 18 redo, 19 in progress, 20 to do.
    Synthesis: 1 to 15 done, 16 in progress, 17 can be started, the others wait for the weighing.
    XRD: 1 to 10 done, 11 done after a redo, 12 in progress, 13 redo, 14 skipped, 15 to do.
    """
    done, redo, in_progress = _Outcome.DONE, _Outcome.REDO, _Outcome.IN_PROGRESS
    work = []
    if batch <= 19:
        work.append(_Work("weighing", {18: redo, 19: in_progress}.get(batch, done)))
    if batch <= 16:
        work.append(_Work("synthesis", in_progress if batch == 16 else done))
    xrd = {11: [redo, done], 12: [in_progress], 13: [redo]}
    if batch <= 13:
        work += [_Work("xrd", outcome) for outcome in xrd.get(batch, [done])]
    return work


def _crystal_work(batch: int, place: int, crystals: Sequence[str]) -> list[_Work]:
    """Batches 1 to 6: all crystals annealed, one measured. Batch 1 also has a hidden SEM step.
    Batch 7: repeated measurements. Batch 8: repeated annealing. One case for each sample.
    Batch 9: a measurement in progress. 10 and 11: annealed. 12: annealing in progress.
    13 to 15: annealing to do. From 16 on there are no crystals yet.
    """
    done, in_progress = _Outcome.DONE, _Outcome.IN_PROGRESS
    annealed = [_Work("annealing", done, crystal) for crystal in crystals]
    if batch == 5 and place == 1:
        return annealed
    if batch <= 6:
        sem = [_Work("sem_edx", done, "C1")] if batch == 1 else []
        return [*annealed, _Work("seebeck_resistivity", done, "C1"), *sem]
    if batch == 7:
        return [*annealed, *_repeated_measurement(place)]
    if batch == 8:
        return _repeated_annealing(place)
    if batch == 9:
        return [*annealed, _Work("seebeck_resistivity", in_progress, "C1")]
    if batch <= 11:
        return annealed
    if batch == 12:
        return [_Work("annealing", in_progress, crystal) for crystal in crystals]
    return []


def _repeated_measurement(place: int) -> list[_Work]:
    """The cell in the end: 1 Redo, 2 Done, 3 Done through the other crystal, 4 Redo although the
    other crystal is in progress, 5 In progress, because the repeat has begun.
    """
    done, redo, in_progress = _Outcome.DONE, _Outcome.REDO, _Outcome.IN_PROGRESS
    outcomes = {
        1: [(redo, "C1")],
        2: [(redo, "C1"), (done, "C1")],
        3: [(redo, "C1"), (done, "C2")],
        4: [(redo, "C1"), (in_progress, "C2")],
        5: [(redo, "C1"), (in_progress, "C1")],
    }[place]
    return [_Work("seebeck_resistivity", outcome, crystal) for outcome, crystal in outcomes]


def _repeated_annealing(place: int) -> list[_Work]:
    """1: annealed twice, the measurement in between is history and is to do again.
    2: the same, measured again. 3: Redo of the annealing, not repeated yet.
    4: like 1 with a crystal that came from sample 5 and was annealed there first.
    5: the sample that the crystal left. One of the two others is annealed.
    """
    done, redo, history = _Outcome.DONE, _Outcome.REDO, _Outcome.HISTORY
    crystal = "moved" if place == 4 else "C1"
    if place == 3:
        return [_Work("annealing", redo, crystal)]
    if place == 5:
        return [_Work("annealing", done, crystal)]
    work = [
        _Work("annealing", history, crystal),
        _Work("seebeck_resistivity", history, crystal),
        _Work("annealing", done, crystal),
    ]
    return [*work, _Work("seebeck_resistivity", done, crystal)] if place == 2 else work


# The plan of the sintered samples


def _plan_sintered_batch(batch: int) -> _BatchPlan:
    x = Decimal("0.1") * batch
    done, in_progress = _Outcome.DONE, _Outcome.IN_PROGRESS
    work = [_Work("weighing", done), _Work("synthesis", done), _Work("xrd", done)]
    if batch == 4:
        work = [_Work("weighing", done), _Work("synthesis", in_progress)]
    return _BatchPlan(
        number=batch,
        label=f"INVENTED-SPS-SYN-{batch:02}",
        work=work,
        samples=[
            _plan_sintered_sample((batch - 1) * 2 + place, x, Decimal(1100 + 100 * place))
            for place in (1, 2)
        ],
    )


def _plan_sintered_sample(number: int, x: Decimal, temperature_c: Decimal) -> _SamplePlan:
    label = f"INVENTED-SPS-{number:02}"
    pellets = {1: ["T1"], 2: ["T1", "T2"], 3: ["T1"], 4: ["T1"], 5: ["T1"], 6: ["T1"]}
    pieces = {
        pellet: _PiecePlan(f"{label}-{pellet}", PieceKind.PELLET)
        for pellet in pellets.get(number, [])
    }
    if number in {1, 2, 5}:
        pieces["B1"] = _PiecePlan(f"{label}-T1-B1", PieceKind.BAR, cut_from="T1")
        pieces["D1"] = _PiecePlan(f"{label}-T1-D1", PieceKind.DISC, cut_from="T1")
    return _SamplePlan(
        label=label,
        composition=f"{1 - x}Al2O3-{x}Cr2O3",
        values=(x, temperature_c),
        pieces=pieces,
        work=_sintered_work(number),
        drop_reason="Invented: the pellet fell into pieces" if number == 6 else None,
    )


def _sintered_work(number: int) -> list[_Work]:
    """1: everything done except the optional Hall.
    2: sintered again after all measurements. The old pellet with its pieces is history, the density
    of the new one is known, and it is to be cut.
    3: Redo of the density. 4: Redo of the sintering. 5: bar measured, disc in progress.
    6: sintered, then dropped. 7 and 8: no pellet yet.
    """
    done, redo, history = _Outcome.DONE, _Outcome.REDO, _Outcome.HISTORY

    def finished(outcome: _Outcome) -> list[_Work]:
        return [
            _Work("sintering", outcome, "T1"),
            _Work("density", outcome, "T1"),
            _Work("cutting", outcome, "T1"),
            _Work("seebeck_resistivity", outcome, "B1"),
            _Work("thermal", outcome, "D1"),
        ]

    return {
        1: finished(done),
        2: [*finished(history), _Work("sintering", done, "T2"), _Work("density", done, "T2")],
        3: [_Work("sintering", done, "T1"), _Work("density", redo, "T1")],
        4: [_Work("sintering", redo, "T1")],
        5: [*finished(done)[:-1], _Work("thermal", _Outcome.IN_PROGRESS, "D1")],
        6: [_Work("sintering", done, "T1")],
    }.get(number, [])


# Saving


async def _get_or_create_account(session: AsyncSession, name: str, email: str) -> Account:
    account = await session.scalar(select(Account).where(func.lower(Account.email) == email))
    if account is not None:
        return account
    password = AccountPassword(password_hash=await hash_in_thread(PASSWORD))
    account = await create_account(session, name=name, email=email, way=password)
    if account is None:
        raise RuntimeError(f"Someone else is adding {email} at the same time")
    return account


async def _add_editor(
    session: AsyncSession, workspace: Workspace, owner: Account, colleague: Account
) -> None:
    member = WorkspaceMember(workspace_id=workspace.id, account_id=colleague.id, role=Role.EDITOR)
    session.add(member)
    await session.flush()
    record_event(
        session,
        actor_id=owner.id,
        action="workspace_member.added",
        changes=[_created(member)],
    )


async def _fill_series(
    session: AsyncSession,
    workspace: Workspace,
    owner: Account,
    colleague: Account,
    *,
    name: str,
    formula: str,
    parameters: Sequence[NewParameter],
    steps: Sequence[_Step],
    batches: Iterable[_BatchPlan],
) -> Series:
    series_id = await create_series(
        session,
        owner.id,
        workspace.id,
        # The steps are added below, because a new series has no hidden ones.
        NewSeries(name=name, formula=formula, parameters=parameters, steps=[]),
        samples=None,
    )
    filling = _Filling(
        session=session,
        series=await session.get_one(Series, series_id),
        owner=owner,
        colleague=colleague,
        parameters=(
            await session.scalars(
                select(SeriesParameter)
                .where(SeriesParameter.series_id == series_id)
                .order_by(SeriesParameter.id)
            )
        ).all(),
    )
    await _add_steps(filling, steps)
    for batch in batches:
        await _add_batch(filling, batch)
    return filling.series


async def _add_steps(filling: _Filling, steps: Sequence[_Step]) -> None:
    session, series = filling.session, filling.series
    types = {
        step_type.code: step_type
        for step_type in await session.scalars(select(StepType).where(StepType.code.is_not(None)))
    }
    for position, step in enumerate(steps, start=1):
        step_type = types[step.code]
        filling.steps[step.code] = SeriesStep(
            series_id=series.id,
            step_type_id=step_type.id,
            name=step_type.name,
            done_on=step.done_on or step_type.done_on,
            position=position,
            is_optional=step.is_optional,
            is_hidden=step.is_hidden,
        )
        if step_type.kind == StepKind.MEASUREMENT:
            filling.measurements.add(step.code)
    session.add_all(filling.steps.values())
    await session.flush()
    requirements = [
        StepRequirement(
            series_id=series.id,
            step_id=filling.steps[step.code].id,
            required_step_id=filling.steps[required].id,
        )
        for step in steps
        for required in step.requires
    ]
    session.add_all(requirements)
    await session.flush()
    _record_filling(filling, [*filling.steps.values(), *requirements])


async def _add_batch(filling: _Filling, batch: _BatchPlan) -> None:
    """The batch with its samples, their pieces and all attempts, as one event."""
    session, series = filling.session, filling.series
    synthesis = Synthesis(workspace_id=series.workspace_id, series_id=series.id, label=batch.label)
    session.add(synthesis)
    await session.flush()

    samples = [
        Sample(
            workspace_id=series.workspace_id,
            series_id=series.id,
            synthesis_id=synthesis.id,
            label=plan.label,
            composition=plan.composition,
            storage_place=f"Invented box {batch.number}" if plan.pieces else None,
            responsible_id=filling.owner.id if batch.number % 2 else filling.colleague.id,
            drop_reason=plan.drop_reason,
        )
        for plan in batch.samples
    ]
    session.add_all(samples)
    await session.flush()

    rows: list[Base] = [synthesis, *samples]
    attempts = _make_attempts(filling, batch.number, batch.work, synthesis, {})
    for plan, sample in zip(batch.samples, samples, strict=True):
        details = _make_details(filling, plan, sample)
        session.add_all(details)
        await session.flush()
        pieces = await _add_pieces(filling, plan, sample)
        rows += [*details, *pieces.values()]
        attempts += _make_attempts(filling, batch.number, plan.work, sample, pieces)
    for attempt in attempts:
        # One by one: the order of the ids is the order of the attempts.
        session.add(attempt)
        await session.flush()
    _record_filling(filling, [*rows, *attempts], samples)


def _make_details(filling: _Filling, plan: _SamplePlan, sample: Sample) -> list[Base]:
    series_id = filling.series.id
    return [
        SampleTag(sample_id=sample.id, name="invented"),
        *(
            SampleParameterValue(
                sample_id=sample.id, parameter_id=parameter.id, series_id=series_id, value=value
            )
            for parameter, value in zip(filling.parameters, plan.values, strict=True)
        ),
        *(
            SkippedStep(
                series_id=series_id, sample_id=sample.id, series_step_id=filling.steps[code].id
            )
            for code in plan.skipped
        ),
    ]


async def _add_pieces(filling: _Filling, plan: _SamplePlan, sample: Sample) -> dict[str, Piece]:
    pieces: dict[str, Piece] = {}
    for key, piece in plan.pieces.items():
        pieces[key] = Piece(
            workspace_id=sample.workspace_id,
            series_id=sample.series_id,
            sample_id=sample.id,
            label=piece.label,
            kind=piece.kind,
            cut_from_id=pieces[piece.cut_from].id if piece.cut_from else None,
        )
        filling.session.add(pieces[key])
        # At once: the next one can be cut from this one.
        await filling.session.flush()
    return pieces


def _make_attempts(
    filling: _Filling,
    batch: int,
    work: Sequence[_Work],
    subject: Synthesis | Sample,
    pieces: Mapping[str, Piece],
) -> list[Attempt]:
    attempts = []
    with_main = set()
    for days, item in enumerate(work):
        step = filling.steps[item.step]
        # One attempt a day. The work on the samples begins when that on their batch has ended.
        started_at = _FIRST_DAY + timedelta(
            days=batch + days + (0 if isinstance(subject, Synthesis) else 5)
        )
        is_measurement = item.step in filling.measurements
        performer = filling.colleague if is_measurement else filling.owner
        attempt = Attempt(
            series_id=filling.series.id,
            series_step_id=step.id,
            done_on=step.done_on,
            synthesis_id=subject.id if isinstance(subject, Synthesis) else None,
            sample_id=subject.id if isinstance(subject, Sample) else None,
            piece_id=pieces[item.piece].id if item.piece else None,
            state=_STATES[item.outcome],
            is_in_history=item.outcome == _Outcome.HISTORY,
            performed_by_id=performer.id,
            started_at=started_at,
        )
        if item.outcome == _Outcome.REDO:
            attempt.redo_reason = _REDO_REASONS[item.step]
        elif item.outcome != _Outcome.IN_PROGRESS:
            # In every second batch the owner of the series confirms for the colleague.
            confirms = performer if batch % 2 else filling.owner
            attempt.confirmed_by_id = confirms.id
            attempt.confirmed_at = started_at + timedelta(hours=6)
        if item.outcome == _Outcome.DONE and item.step not in with_main:
            attempt.is_main = True
            with_main.add(item.step)
        attempts.append(attempt)
    return attempts


_STATES = {
    _Outcome.IN_PROGRESS: AttemptState.IN_PROGRESS,
    _Outcome.DONE: AttemptState.DONE,
    _Outcome.REDO: AttemptState.REDO,
    _Outcome.HISTORY: AttemptState.DONE,
}


def _record_filling(
    filling: _Filling, rows: Iterable[Base], samples: Iterable[Sample] = ()
) -> None:
    record_event(
        filling.session,
        actor_id=filling.owner.id,
        action="series.filled",
        changes=[_created(row) for row in rows],
        sample_ids=[sample.id for sample in samples],
    )


_KINDS: dict[type[Base], str] = {
    Attempt: "attempt",
    Piece: "piece",
    Sample: "sample",
    SampleParameterValue: "sample_parameter_value",
    SampleTag: "sample_tag",
    SeriesStep: "series_step",
    SkippedStep: "skipped_step",
    StepRequirement: "step_requirement",
    Synthesis: "synthesis",
    WorkspaceMember: "workspace_member",
}


def _created(row: Base) -> Change:
    names = [column.key for column in inspect(type(row)).column_attrs]
    return Change(
        kind=_KINDS[type(row)],
        id=row.id,
        old=None,
        new={name: getattr(row, name) for name in names if name not in _FILLED_IN},
    )


def check_is_local(database_url: str) -> None:
    url = make_url(database_url)
    # The driver prefers an address after the question mark to the one before it.
    if url.host not in _LOCAL_HOSTS or {"host", "hostaddr", "service"} & url.query.keys():
        raise SystemExit(f"Invented data is only for a local database, and not for {url.host}")


async def main() -> None:
    database_url = os.environ["SAMPLE_HUB_DATABASE_URL"]
    check_is_local(database_url)
    # All or nothing: the commits of the services only end savepoints of this transaction.
    async with (
        open_engine(database_url) as engine,
        engine.begin() as connection,
        AsyncSession(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session,
    ):
        invented = await add_invented_series(session)
    sys.stdout.write(
        f'Added the workspace "{invented.workspace.name}" with two invented series.'
        f" Sign in as {OWNER_EMAIL} or {COLLEAGUE_EMAIL} with {PASSWORD}."
        " An account that existed before keeps its own password.\n"
    )


if __name__ == "__main__":
    asyncio.run(main())
