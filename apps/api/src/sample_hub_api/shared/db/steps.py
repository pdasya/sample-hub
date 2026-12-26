"""Step types, and the plan of a series: its steps and what has to be done before each."""

from enum import StrEnum, auto
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin

DONE_ON_CHECK = "done_on IN ('synthesis', 'sample', 'crystal', 'powder', 'pellet', 'bar', 'disc')"


class StepKind(StrEnum):
    PREPARATION = auto()
    MEASUREMENT = auto()


class StepResult(StrEnum):
    """What a step needs before it can be confirmed as done."""

    FILE = auto()
    NUMBER = auto()
    MASSES = auto()
    # Nothing: a person only confirms that it was done.
    CHECK = auto()


class DoneOn(StrEnum):
    """The whole batch, the whole sample, or a piece of one kind, named as in PieceKind."""

    SYNTHESIS = auto()
    SAMPLE = auto()
    CRYSTAL = auto()
    POWDER = auto()
    PELLET = auto()
    BAR = auto()
    DISC = auto()


class StepType(TimestampMixin, Base):
    """What a step is. The code asks for these properties and never for a particular type."""

    __tablename__ = "step_types"
    __table_args__ = (
        UniqueConstraint("code"),
        # The API may not write `code`, so it cannot add a type that every workspace would see.
        CheckConstraint("(workspace_id IS NULL) = (code IS NOT NULL)", name="built_in"),
        CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name="code"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint("kind IN ('preparation', 'measurement')", name="kind"),
        CheckConstraint("result IN ('file', 'number', 'masses', 'check')", name="result"),
        CheckConstraint("(result = 'number') = (unit_id IS NOT NULL)", name="unit"),
        CheckConstraint(DONE_ON_CHECK, name="done_on"),
        Index(None, "unit_id"),
    )

    # Empty for the built-in types, which every workspace can use.
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT")
    )
    # Only of the built-in types. The default does not exist: it keeps the column, which the API may
    # not write, out of the INSERT.
    code: Mapped[str | None] = mapped_column(server_default=FetchedValue())
    name: Mapped[str]
    kind: Mapped[str]
    result: Mapped[str]
    # The usual unit of a result that is a number. It also says which quantity it is.
    unit_id: Mapped[UUID | None] = mapped_column(ForeignKey("units.id", ondelete="RESTRICT"))
    # The usual one. What counts is `done_on` of the step in the series.
    done_on: Mapped[str]


Index(
    "step_types_name_key",
    StepType.workspace_id,
    func.lower(StepType.name),
    unique=True,
    postgresql_nulls_not_distinct=True,
)


class SeriesStep(TimestampMixin, Base):
    """One step in the plan of one series."""

    __tablename__ = "series_steps"
    __table_args__ = (
        # For the foreign keys of the requirements and of the skipped steps.
        UniqueConstraint("id", "series_id"),
        # For the foreign key of the attempts. With attempts, `done_on` cannot change any more.
        UniqueConstraint("id", "series_id", "done_on"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(DONE_ON_CHECK, name="done_on"),
        Index(None, "series_id"),
        Index(None, "step_type_id"),
    )

    series_id: Mapped[UUID] = mapped_column(ForeignKey("series.id", ondelete="CASCADE"))
    step_type_id: Mapped[UUID] = mapped_column(ForeignKey("step_types.id", ondelete="RESTRICT"))
    name: Mapped[str]
    done_on: Mapped[str]
    # The order of the columns. It says nothing about what has to be done first.
    position: Mapped[int]
    is_optional: Mapped[bool] = mapped_column(server_default=text("false"))
    # Removed from the plan, but kept with its attempts.
    is_hidden: Mapped[bool] = mapped_column(server_default=text("false"))


# A hidden step does not keep its name from the one that replaces it.
Index(
    "series_steps_name_key",
    SeriesStep.series_id,
    func.lower(SeriesStep.name),
    unique=True,
    postgresql_where=text("NOT is_hidden"),
)


class StepRequirement(Base):
    """`required_step_id` has to be done before `step_id`."""

    __tablename__ = "step_requirements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["required_step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("step_id", "required_step_id"),
        CheckConstraint("step_id <> required_step_id", name="not_itself"),
        Index(None, "required_step_id"),
    )

    series_id: Mapped[UUID]
    step_id: Mapped[UUID]
    required_step_id: Mapped[UUID]


class SkippedStep(Base):
    """A step that one sample does not need."""

    __tablename__ = "skipped_steps"
    __table_args__ = (
        ForeignKeyConstraint(
            ["sample_id", "series_id"], ["samples.id", "samples.series_id"], ondelete="CASCADE"
        ),
        # RESTRICT: removing a step must not silently remove what was decided for the samples.
        ForeignKeyConstraint(
            ["series_step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("sample_id", "series_step_id"),
        Index(None, "series_step_id"),
    )

    series_id: Mapped[UUID]
    sample_id: Mapped[UUID]
    series_step_id: Mapped[UUID]
