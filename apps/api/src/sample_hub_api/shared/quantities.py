"""Units of quantities, and the conversion to SI and back."""

import unicodedata
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.quantities import Quantity, Unit


class UnitMismatchError(Exception):
    """There is no such quantity, or it is not measured in this unit."""


async def find_unit(session: AsyncSession, quantity: str, symbol: str) -> Unit:
    """The unit with this symbol, only if it belongs to the quantity with this code.

    The case counts, because mW is not MW. Characters that look the same are treated as one.
    """
    # PostgreSQL cannot store this character and would fail on it.
    if "\0" in quantity or "\0" in symbol:
        raise UnitMismatchError
    unit = await session.scalar(
        select(Unit)
        .join(Unit.quantity)
        .where(Quantity.code == quantity, Unit.symbol == _normalize(symbol))
    )
    if unit is None:
        raise UnitMismatchError
    return unit


def to_si(value: Decimal, unit: Unit) -> float:
    """For parameter values the database does the same, in the trigger `set_value_si`."""
    return float(value * unit.si_factor + unit.si_offset)


def from_si(value_si: float, unit: Unit) -> float:
    # Through the shortest decimal, so that 873.15 K gives 600 °C and not 599.9999999999999.
    return float((Decimal(repr(value_si)) - unit.si_offset) / unit.si_factor)


def _normalize(symbol: str) -> str:
    greek_mu, micro_sign = "\u03bc", "\u00b5"
    return unicodedata.normalize("NFC", symbol).replace(greek_mu, micro_sign)
