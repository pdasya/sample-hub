"""One cell of the matrix: every attempt of a sample at a step, on each piece of its own."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from sample_hub_api.shared.access.series import open_series_ids
from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.attempts import Attempt
from sample_hub_api.shared.db.pieces import Piece
from sample_hub_api.shared.db.samples import Sample, Synthesis
from sample_hub_api.shared.db.steps import DoneOn, SeriesStep
from sample_hub_api.shared.progress.cells import (
    CellStatus,
    PieceAttempt,
    decides_status,
    find_replaced_pieces,
    work_out_status,
)
from sample_hub_api.shared.progress.series import find_progress


class CellNotFoundError(Exception):
    """The series has no such sample or no such step, or the step is hidden."""


class CellAttempt(NamedTuple):
    attempt: Attempt
    # None means unknown, as after an import.
    performed_by: str | None
    confirmed_by: str | None


class CellSynthesis(NamedTuple):
    label: str
    # This sample included.
    sample_count: int


@dataclass(frozen=True, slots=True)
class CellPiece:
    id: UUID
    label: str
    cut_from: str | None
    # None if the piece was replaced, see `find_replaced_pieces()`.
    status: CellStatus | None
    decides_status: bool
    attempts: Sequence[CellAttempt]


@dataclass(frozen=True, slots=True)
class CellDetails:
    status: CellStatus
    # As in `MatrixCell`.
    waits_for: Sequence[UUID] | None
    # Only for a step on the whole synthesis.
    synthesis: CellSynthesis | None
    # Only for a step on pieces: all of the right kind, also those without an attempt.
    pieces: Sequence[CellPiece]
    # Only for a step on the whole sample or synthesis.
    attempts: Sequence[CellAttempt]


async def load_cell(
    session: AsyncSession, account_id: UUID, series_id: UUID, sample_id: UUID, step_id: UUID
) -> CellDetails:
    """The attempts are the newest first, those in history included."""
    found = (
        await session.execute(
            select(Sample, SeriesStep.done_on)
            .join(SeriesStep, SeriesStep.series_id == Sample.series_id)
            .where(
                Sample.id == sample_id,
                Sample.series_id == series_id,
                Sample.series_id.in_(open_series_ids(account_id)),
                SeriesStep.id == step_id,
                SeriesStep.is_hidden.is_(False),
            )
        )
    ).one_or_none()
    if found is None:
        raise CellNotFoundError
    sample, done_on = found
    progress = (await find_progress(session, select(Sample.id).where(Sample.id == sample_id)))[
        series_id
    ]
    status = progress.statuses[sample_id][step_id]
    is_on_synthesis = done_on == DoneOn.SYNTHESIS
    attempts = await _load_attempts(session, sample, step_id, is_on_synthesis=is_on_synthesis)
    is_on_pieces = done_on not in {DoneOn.SYNTHESIS, DoneOn.SAMPLE}
    return CellDetails(
        status=status,
        waits_for=progress.waits_for.get(sample_id, {}).get(step_id),
        synthesis=await _load_synthesis(session, sample.synthesis_id)
        if is_on_synthesis and sample.synthesis_id
        else None,
        pieces=await _load_pieces(session, sample_id, done_on, status, attempts)
        if is_on_pieces
        else [],
        attempts=[] if is_on_pieces else attempts,
    )


async def _load_attempts(
    session: AsyncSession, sample: Sample, step_id: UUID, *, is_on_synthesis: bool
) -> list[CellAttempt]:
    performer, confirmer = aliased(Account), aliased(Account)
    rows = await session.execute(
        select(Attempt, performer.name, confirmer.name)
        .outerjoin(performer, performer.id == Attempt.performed_by_id)
        .outerjoin(confirmer, confirmer.id == Attempt.confirmed_by_id)
        .where(
            Attempt.series_step_id == step_id,
            Attempt.synthesis_id == sample.synthesis_id
            if is_on_synthesis
            else Attempt.sample_id == sample.id,
        )
        .order_by(Attempt.id.desc())
    )
    return [CellAttempt(*row) for row in rows]


async def _load_synthesis(session: AsyncSession, synthesis_id: UUID) -> CellSynthesis:
    row = await session.execute(
        select(Synthesis.label, func.count(Sample.id))
        .join(Sample, Sample.synthesis_id == Synthesis.id)
        .where(Synthesis.id == synthesis_id)
        .group_by(Synthesis.id)
    )
    return CellSynthesis(*row.one())


async def _load_pieces(
    session: AsyncSession,
    sample_id: UUID,
    kind: str,
    cell_status: CellStatus,
    attempts: Sequence[CellAttempt],
) -> list[CellPiece]:
    """In the order in which they were added."""
    of_piece: dict[UUID | None, list[CellAttempt]] = defaultdict(list)
    for item in attempts:
        of_piece[item.attempt.piece_id].append(item)
    pellet = aliased(Piece)
    rows = (
        await session.execute(
            select(Piece.id, Piece.label, Piece.cut_from_id, pellet.label)
            .outerjoin(pellet, pellet.id == Piece.cut_from_id)
            .where(Piece.sample_id == sample_id, Piece.kind == kind)
            .order_by(Piece.id)
        )
    ).all()
    replaced = await find_replaced_pieces(
        session, {piece_id: pellet_id for piece_id, _, pellet_id, _ in rows}
    )
    pieces = []
    for piece_id, label, _, cut_from in rows:
        own = of_piece[piece_id]
        status = None if piece_id in replaced else _work_out_piece_status(own)
        pieces.append(
            CellPiece(
                id=piece_id,
                label=label,
                cut_from=cut_from,
                status=status,
                decides_status=status is not None and decides_status(status, cell_status),
                attempts=own,
            )
        )
    return pieces


def _work_out_piece_status(attempts: Sequence[CellAttempt]) -> CellStatus:
    """`attempts` are those of one piece, the newest first."""
    return work_out_status(
        PieceAttempt(item.attempt.piece_id, item.attempt.state)
        for item in reversed(attempts)
        if not item.attempt.is_in_history
    )
