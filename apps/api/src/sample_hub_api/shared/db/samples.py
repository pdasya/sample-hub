"""Series, their parameters, syntheses and samples.

A sample belongs to one series, and through it to a workspace. Which people may see or change it is
decided by the series, see `shared/access/series.py`.
"""

from decimal import Decimal
from enum import StrEnum, auto
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin, one_line_check

FORMULA_MAX_LENGTH = 200
LABEL_MAX_LENGTH = 100
STORAGE_PLACE_MAX_LENGTH = 200
DROP_REASON_MAX_LENGTH = 2000

# Text from a table or a file name can hold characters that nobody sees or tells from a space or a
# hyphen: no-break space, soft hyphen, General Punctuation, minus sign, wide space, byte order mark.
# With them, or with é written as two characters, two labels could look the same.
LABEL_CHECK = one_line_check("label", LABEL_MAX_LENGTH)
LABEL_CHARACTERS_CHECK = (
    r"label IS NFC NORMALIZED AND label !~ '[\u00A0\u00AD\u2000-\u206F\u2212\u3000\uFEFF]'"
)


class ExactNumeric(Numeric[Decimal]):
    """Also saves a change from 0.1 to 0.10, which are equal as numbers."""

    def compare_values(self, x: Any, y: Any) -> bool:
        return repr(x) == repr(y)


class GroupAccess(StrEnum):
    """What a series allows to members of the workspace who have no role of their own in it."""

    NONE = auto()
    VIEW = auto()
    # For everyone whose role in the workspace allows it. A Viewer there still only sees the series.
    EDIT = auto()


class Series(TimestampMixin, Base):
    __tablename__ = "series"
    __table_args__ = (
        # For the foreign key of the samples, which keeps them in the workspace of their series.
        UniqueConstraint("id", "workspace_id"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(one_line_check("formula", FORMULA_MAX_LENGTH), name="formula"),
        CheckConstraint("group_access IN ('none', 'view', 'edit')", name="group_access"),
        Index(None, "workspace_id"),
        Index(None, "owner_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    # Two series can have the same name.
    name: Mapped[str]
    # The general formula, with parameters in it. Empty if the samples have none in common.
    formula: Mapped[str | None]
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    group_access: Mapped[GroupAccess] = mapped_column(Text, server_default=GroupAccess.VIEW)
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


class SeriesMember(TimestampMixin, Base):
    """A role that a member of the workspace was given in one series. Its owner has no row here."""

    __tablename__ = "series_members"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            ondelete="CASCADE",
        ),
        # Nobody has a role in a series of a workspace that they do not belong to.
        ForeignKeyConstraint(
            ["workspace_id", "account_id"],
            ["workspace_members.workspace_id", "workspace_members.account_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("series_id", "account_id"),
        # Names of `Role` in `shared/access/roles.py`. The owner is in the series itself.
        CheckConstraint("role IN ('editor', 'viewer')", name="role"),
        Index(None, "workspace_id", "account_id"),
    )

    series_id: Mapped[UUID]
    # The one of the series, repeated here for the foreign key of the member.
    workspace_id: Mapped[UUID]
    account_id: Mapped[UUID]
    role: Mapped[str]


class SeriesParameter(TimestampMixin, Base):
    """What varies in a series. All parameters are equal, so nothing marks a main one."""

    __tablename__ = "series_parameters"
    __table_args__ = (
        UniqueConstraint("series_id", "name"),
        # For the foreign key of the values, which keeps them in the series of their sample.
        UniqueConstraint("id", "series_id"),
        CheckConstraint(NAME_CHECK, name="name"),
        Index(None, "unit_id"),
    )

    series_id: Mapped[UUID] = mapped_column(ForeignKey("series.id", ondelete="CASCADE"))
    name: Mapped[str]
    # The unit in which the values were entered. It also says which quantity varies.
    unit_id: Mapped[UUID] = mapped_column(ForeignKey("units.id", ondelete="RESTRICT"))


class Synthesis(TimestampMixin, Base):
    """One batch. Several samples can come from it, such as parts annealed at other temperatures."""

    __tablename__ = "syntheses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            ondelete="RESTRICT",
        ),
        # For the foreign key of the samples, which keeps them in the series of their synthesis.
        UniqueConstraint("id", "series_id"),
        CheckConstraint(LABEL_CHECK, name="label"),
        CheckConstraint(LABEL_CHARACTERS_CHECK, name="label_characters"),
        Index(None, "series_id", "workspace_id"),
    )

    # The one of the series, repeated here so that the label can be unique in it.
    workspace_id: Mapped[UUID]
    series_id: Mapped[UUID]
    label: Mapped[str]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


Index("syntheses_label_key", Synthesis.workspace_id, func.lower(Synthesis.label), unique=True)


class Sample(TimestampMixin, Base):
    """One combination of the parameters of its series. Repeating a synthesis gives another sample
    with the same values, so a combination is not unique.
    """

    __tablename__ = "samples"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["synthesis_id", "series_id"],
            ["syntheses.id", "syntheses.series_id"],
            ondelete="RESTRICT",
        ),
        # For the foreign keys of the values, see SeriesParameter, and of the pieces.
        UniqueConstraint("id", "series_id"),
        CheckConstraint(LABEL_CHECK, name="label"),
        CheckConstraint(LABEL_CHARACTERS_CHECK, name="label_characters"),
        CheckConstraint(one_line_check("composition", FORMULA_MAX_LENGTH), name="composition"),
        CheckConstraint(
            one_line_check("storage_place", STORAGE_PLACE_MAX_LENGTH), name="storage_place"
        ),
        CheckConstraint(
            f"char_length(drop_reason) <= {DROP_REASON_MAX_LENGTH}"
            " AND drop_reason ~ '[^[:space:]]'",
            name="drop_reason",
        ),
        Index(None, "series_id", "workspace_id"),
        Index(None, "synthesis_id", "series_id"),
        Index(None, "responsible_id"),
    )

    # The one of the series, repeated here so that the label can be unique in it.
    workspace_id: Mapped[UUID]
    series_id: Mapped[UUID]
    # Empty while it is not known which batch the sample comes from.
    synthesis_id: Mapped[UUID | None]
    # What people call the ID of the sample and write on its container.
    label: Mapped[str]
    # The nominal one, as intended before weighing.
    composition: Mapped[str | None]
    storage_place: Mapped[str | None]
    # The person in charge. Empty while there is none.
    responsible_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT")
    )
    # Why the sample is out of the work, such as a broken ampoule. Empty while it is not dropped.
    drop_reason: Mapped[str | None]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


# Labels that differ only in letter case are easily confused on a container and in a file name.
Index("samples_label_key", Sample.workspace_id, func.lower(Sample.label), unique=True)


class SampleParameterValue(TimestampMixin, Base):
    """The value that a sample has for one parameter of its series. No row means not known."""

    __tablename__ = "sample_parameter_values"
    __table_args__ = (
        ForeignKeyConstraint(
            ["sample_id", "series_id"], ["samples.id", "samples.series_id"], ondelete="CASCADE"
        ),
        # RESTRICT: removing a parameter must not silently remove what was entered for it.
        ForeignKeyConstraint(
            ["parameter_id", "series_id"],
            ["series_parameters.id", "series_parameters.series_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("sample_id", "parameter_id"),
        # `numeric` also has these three, and NaN would count as the largest value.
        CheckConstraint("value NOT IN ('NaN', 'Infinity', '-Infinity')", name="value"),
        # Also finds the samples within a range of the parameter.
        Index(None, "parameter_id", "value"),
    )

    sample_id: Mapped[UUID]
    parameter_id: Mapped[UUID]
    series_id: Mapped[UUID]
    # In the unit of the parameter, with the decimal places that were entered: 0.10 stays 0.10.
    value: Mapped[Decimal] = mapped_column(ExactNumeric)
    # The same value in SI. The database calculates it whenever a row is written, so that the two
    # cannot differ. Never set it.
    value_si: Mapped[float] = mapped_column(
        server_default=FetchedValue(), server_onupdate=FetchedValue()
    )


class SampleTag(Base):
    __tablename__ = "sample_tags"
    __table_args__ = (CheckConstraint(NAME_CHECK, name="name"),)

    sample_id: Mapped[UUID] = mapped_column(ForeignKey("samples.id", ondelete="CASCADE"))
    name: Mapped[str]


Index("sample_tags_name_key", SampleTag.sample_id, func.lower(SampleTag.name), unique=True)
