"""Attempts: every execution of a step."""

from datetime import datetime
from enum import StrEnum, auto
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import Base, TimestampMixin

REDO_REASON_MAX_LENGTH = 2000


class AttemptState(StrEnum):
    """There is none for "to do": a step without an attempt is still to be done."""

    IN_PROGRESS = auto()
    DONE = auto()
    REDO = auto()


class Attempt(TimestampMixin, Base):
    """A repeat is another attempt. The earlier one stays, with everything that belongs to it."""

    __tablename__ = "attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_step_id", "series_id", "done_on"],
            ["series_steps.id", "series_steps.series_id", "series_steps.done_on"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["synthesis_id", "series_id"],
            ["syntheses.id", "syntheses.series_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["sample_id", "series_id"], ["samples.id", "samples.series_id"], ondelete="RESTRICT"
        ),
        # Only a piece of the kind that the step is done on. When the piece moves to another sample,
        # the database moves its attempts along, without a new version. A new kind of the piece is
        # refused, because `done_on` would no longer be the one of the step.
        ForeignKeyConstraint(
            ["piece_id", "sample_id", "done_on"],
            ["pieces.id", "pieces.sample_id", "pieces.kind"],
            ondelete="RESTRICT",
            onupdate="CASCADE",
        ),
        # For the foreign key of the measurements, which keeps them in the series of their attempt.
        UniqueConstraint("id", "series_id"),
        CheckConstraint(
            "(done_on = 'synthesis') = (synthesis_id IS NOT NULL)"
            " AND (done_on = 'synthesis') = (sample_id IS NULL)"
            " AND (done_on IN ('synthesis', 'sample')) = (piece_id IS NULL)",
            name="done_on",
        ),
        CheckConstraint("state IN ('in_progress', 'done', 'redo')", name="state"),
        CheckConstraint("(state = 'redo') = (redo_reason IS NOT NULL)", name="redo_reason"),
        CheckConstraint(
            f"char_length(redo_reason) <= {REDO_REASON_MAX_LENGTH}"
            " AND redo_reason ~ '[^[:space:]]'",
            name="redo_reason_text",
        ),
        CheckConstraint(
            "(confirmed_at IS NULL) = (confirmed_by_id IS NULL)"
            " AND (state <> 'done' OR confirmed_at IS NOT NULL)"
            " AND (state <> 'in_progress' OR confirmed_at IS NULL)",
            name="confirmed",
        ),
        CheckConstraint("NOT (is_main AND state = 'redo')", name="main_not_redo"),
        # At most one main attempt of a step, for a sample across all its pieces.
        Index(
            "attempts_main_of_sample_key",
            "sample_id",
            "series_step_id",
            unique=True,
            postgresql_where=text("is_main"),
        ),
        Index(
            "attempts_main_of_synthesis_key",
            "synthesis_id",
            "series_step_id",
            unique=True,
            postgresql_where=text("is_main"),
        ),
        Index(None, "series_step_id"),
        Index(None, "synthesis_id"),
        Index(None, "sample_id"),
        Index(None, "piece_id"),
        Index(None, "performed_by_id"),
        Index(None, "confirmed_by_id"),
    )

    series_id: Mapped[UUID]
    series_step_id: Mapped[UUID]
    # The one of the step. It decides which of the next three are set.
    done_on: Mapped[str]
    # For a step on the whole batch. Its samples read the attempt through their synthesis.
    synthesis_id: Mapped[UUID | None]
    # For a step on a sample or on a piece, then always the sample that the piece belongs to now.
    sample_id: Mapped[UUID | None]
    piece_id: Mapped[UUID | None]
    state: Mapped[str] = mapped_column(server_default=AttemptState.IN_PROGRESS)
    # Why the step has to be repeated.
    redo_reason: Mapped[str | None]
    # The attempt that plots and modules read.
    is_main: Mapped[bool] = mapped_column(server_default=text("false"))
    # No longer valid, because an earlier step was repeated. It does not count in any status.
    is_in_history: Mapped[bool] = mapped_column(server_default=text("false"))
    # Who did the work and when it began. Empty means unknown, as after an import.
    performed_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT")
    )
    started_at: Mapped[datetime | None]
    # Who confirmed that the step is done. Kept if the attempt is sent to Redo afterwards.
    confirmed_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT")
    )
    confirmed_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}
