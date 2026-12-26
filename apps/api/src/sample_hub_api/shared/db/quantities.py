"""Quantities and their units.

They are rows, so that a new one needs no change of the code. The migrations add them.
"""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sample_hub_api.shared.db.base import NAME_CHECK, Base, one_line_check

UNIT_SYMBOL_MAX_LENGTH = 40


class Quantity(Base):
    __tablename__ = "quantities"
    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name="code"),
        CheckConstraint(NAME_CHECK, name="name"),
    )

    # What the API and the modules call it. The name is for people.
    code: Mapped[str]
    name: Mapped[str]

    units: Mapped[list["Unit"]] = relationship(
        back_populates="quantity", lazy="raise", passive_deletes="all", order_by="Unit.id"
    )


class Unit(Base):
    """A unit of one quantity: value in SI = value * si_factor + si_offset."""

    __tablename__ = "units"
    __table_args__ = (
        UniqueConstraint("quantity_id", "symbol"),
        CheckConstraint(one_line_check("symbol", UNIT_SYMBOL_MAX_LENGTH), name="symbol"),
        # The Greek mu looks like the micro sign. NFC already replaces the signs for ohm, kelvin
        # and angstrom with the letters.
        CheckConstraint(
            r"symbol IS NFC NORMALIZED AND symbol !~ '\u03BC'", name="symbol_characters"
        ),
        # `numeric` also has NaN and Infinity, and both count as larger than 0.
        CheckConstraint("si_factor > 0 AND si_factor < 'Infinity'", name="si_factor"),
        CheckConstraint("si_offset NOT IN ('NaN', 'Infinity', '-Infinity')", name="si_offset"),
        Index("units_default_key", "quantity_id", unique=True, postgresql_where=text("is_default")),
    )

    quantity_id: Mapped[UUID] = mapped_column(ForeignKey("quantities.id", ondelete="RESTRICT"))
    symbol: Mapped[str]
    si_factor: Mapped[Decimal]
    # Only for a scale with another zero, such as °C.
    si_offset: Mapped[Decimal] = mapped_column(server_default=text("0"))
    # The one that screens show unless a person chose another.
    is_default: Mapped[bool] = mapped_column(server_default=text("false"))

    quantity: Mapped[Quantity] = relationship(back_populates="units", lazy="raise")
