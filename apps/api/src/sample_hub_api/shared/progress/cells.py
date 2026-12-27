"""The status of a cell: how far one sample has come with one step.

Every screen, queue and export takes the status from here, and no table holds a copy of it.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from enum import StrEnum, auto
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, func, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.attempts import Attempt, AttemptState
from sample_hub_api.shared.db.samples import Sample
from sample_hub_api.shared.db.steps import SeriesStep, SkippedStep


class CellStatus(StrEnum):
    TO_DO = auto()
    IN_PROGRESS = auto()
    DONE = auto()
    REDO = auto()
    SKIPPED = auto()


class PieceAttempt(NamedTuple):
    # None for a step on the whole sample or on its synthesis.
    piece_id: UUID | None
    state: str


# By the ID of the sample, then of the step.
type CellStatuses = dict[UUID, dict[UUID, CellStatus]]


def work_out_status(attempts: Iterable[PieceAttempt]) -> CellStatus:
    """From the attempts of one sample at one step, the oldest first and without those in history.

    One confirmed result is enough, also when another attempt was added after it: a result that is
    no longer valid is in history. Without one, the latest attempt on each piece counts, so a Redo
    ends when its repeat begins.
    """
    latest: dict[UUID | None, str] = {}
    for piece_id, state in attempts:
        if state == AttemptState.DONE:
            return CellStatus.DONE
        latest[piece_id] = state
    if AttemptState.REDO in latest.values():
        return CellStatus.REDO
    return CellStatus.IN_PROGRESS if latest else CellStatus.TO_DO


def decides_status(piece_status: CellStatus, cell_status: CellStatus) -> bool:
    """Whether the cell has its status because of this piece. More than one can.

    `piece_status` is what `work_out_status()` gives for the attempts of the piece alone. The cell
    has the first one of Done, Redo and In progress that any of its pieces has, so the pieces with
    the same status are those that decide. To do and Skipped come from no piece.
    """
    return piece_status == cell_status and cell_status not in {CellStatus.TO_DO, CellStatus.SKIPPED}


async def find_replaced_pieces(
    session: AsyncSession, pellets: Mapping[UUID, UUID | None]
) -> set[UUID]:
    """Those of the pieces that are out of use, such as a pellet after its sintering was repeated.

    `pellets` has the pieces, each with the pellet that it was cut from. No column says that a piece
    was replaced. It shows in its attempts: all of them, at every step, are in history. A crystal
    that was annealed again has the new annealing outside of it. A piece without attempts goes with
    its pellet.
    """
    asked = {*pellets, *(pellet_id for pellet_id in pellets.values() if pellet_id)}
    rows = await session.execute(
        select(Attempt.piece_id, func.bool_and(Attempt.is_in_history))
        .where(Attempt.piece_id.in_(asked))
        .group_by(Attempt.piece_id)
    )
    only_history = {piece_id: is_replaced for piece_id, is_replaced in rows}
    return {
        piece_id
        for piece_id, pellet_id in pellets.items()
        if only_history.get(piece_id, only_history.get(pellet_id, False))
    }


async def find_cell_statuses(session: AsyncSession, sample_ids: Select[UUID]) -> CellStatuses:
    """For the samples that the query `sample_ids` selects, each with every step of its series.

    Hidden steps and dropped samples are included; the caller leaves out what it does not show.
    Whether the person may see the samples has to be checked in `sample_ids`. It runs more than
    once, so with a limit it has to order by something unique.
    """
    cells = await session.execute(
        select(Sample.id, SeriesStep.id, SkippedStep.id.is_not(None))
        .outerjoin(SeriesStep, SeriesStep.series_id == Sample.series_id)
        .outerjoin(
            SkippedStep,
            and_(SkippedStep.sample_id == Sample.id, SkippedStep.series_step_id == SeriesStep.id),
        )
        .where(Sample.id.in_(sample_ids))
    )
    attempts = await _find_attempts(session, sample_ids)
    statuses: CellStatuses = {}
    for sample_id, step_id, is_skipped in cells:
        steps = statuses.setdefault(sample_id, {})
        # A series can have no steps yet.
        if step_id is None:
            continue
        steps[step_id] = (
            CellStatus.SKIPPED
            if is_skipped
            else work_out_status(attempts.get((sample_id, step_id), ()))
        )
    return statuses


async def _find_attempts(
    session: AsyncSession, sample_ids: Select[UUID]
) -> dict[tuple[UUID, UUID], list[PieceAttempt]]:
    """By sample and step. An attempt on a shared synthesis is found for each of its samples."""

    def joined(on: ColumnElement[bool]) -> Select[UUID, UUID, UUID, UUID | None, str]:
        return (
            select(
                Attempt.id,
                Sample.id.label("cell_sample_id"),
                Attempt.series_step_id,
                Attempt.piece_id,
                Attempt.state,
            )
            .join(Sample, on)
            .where(Sample.id.in_(sample_ids), Attempt.is_in_history.is_(False))
        )

    # Two queries instead of one with OR, which could not use the indexes.
    both = union_all(
        joined(Attempt.sample_id == Sample.id), joined(Attempt.synthesis_id == Sample.synthesis_id)
    ).subquery()
    found: dict[tuple[UUID, UUID], list[PieceAttempt]] = defaultdict(list)
    for _, sample_id, step_id, piece_id, state in await session.execute(
        select(both).order_by(both.c.id)
    ):
        found[sample_id, step_id].append(PieceAttempt(piece_id, state))
    return found
