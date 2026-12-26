"""Pieces of samples: crystals, powders, pellets, and the bars and discs cut from pellets."""

from enum import StrEnum, auto
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import Base, TimestampMixin
from sample_hub_api.shared.db.samples import LABEL_CHARACTERS_CHECK, LABEL_CHECK


class PieceKind(StrEnum):
    CRYSTAL = auto()
    POWDER = auto()
    PELLET = auto()
    BAR = auto()
    DISC = auto()


class Piece(TimestampMixin, Base):
    """It belongs to one sample at a time. Moved to another sample, it stays the same row, so what
    refers to it moves along.
    """

    __tablename__ = "pieces"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["sample_id", "series_id"], ["samples.id", "samples.series_id"], ondelete="RESTRICT"
        ),
        # Only a pellet of the same series. Not always of the same sample: one of the two may move.
        ForeignKeyConstraint(
            ["cut_from_id", "series_id", "cut_from_kind"],
            ["pieces.id", "pieces.series_id", "pieces.kind"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "series_id", "kind"),
        # For the foreign key of the attempts, which follow a piece to another sample.
        UniqueConstraint("id", "sample_id", "kind"),
        CheckConstraint("kind IN ('crystal', 'powder', 'pellet', 'bar', 'disc')", name="kind"),
        CheckConstraint("(kind IN ('bar', 'disc')) = (cut_from_id IS NOT NULL)", name="cut_from"),
        CheckConstraint(LABEL_CHECK, name="label"),
        CheckConstraint(LABEL_CHARACTERS_CHECK, name="label_characters"),
        Index(None, "series_id", "workspace_id"),
        Index(None, "sample_id", "series_id"),
        Index(None, "cut_from_id"),
    )

    # The one of the series, repeated here so that the label can be unique in it.
    workspace_id: Mapped[UUID]
    # The one of the sample. It cannot change, so a piece moves only within its series.
    series_id: Mapped[UUID]
    sample_id: Mapped[UUID]
    label: Mapped[str]
    kind: Mapped[str]
    # The pellet that a bar or a disc was cut from. Empty for the other kinds.
    cut_from_id: Mapped[UUID | None]
    # Always the same, so that the foreign key can ask for a pellet.
    cut_from_kind: Mapped[str] = mapped_column(Computed("'pellet'::text", persisted=True))
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


Index("pieces_label_key", Piece.workspace_id, func.lower(Piece.label), unique=True)
