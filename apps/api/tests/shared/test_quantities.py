"""The conversion to SI and back. All values are invented."""

from decimal import Decimal
from math import pi

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sample_hub_api.shared.db.quantities import Quantity
from sample_hub_api.shared.db.samples import SampleParameterValue
from sample_hub_api.shared.quantities import UnitMismatchError, find_unit, from_si, to_si
from tests.factories import (
    make_account,
    make_parameter,
    make_personal_workspace,
    make_sample,
    make_series,
)

# What 2 of each unit is in SI, worked out by hand.
TWO_IN_SI: dict[str, dict[str, float]] = {
    "number": {"1": 2, "%": 0.02},
    "temperature": {"K": 2, "°C": 275.15},
    "temperature_rate": {"K/s": 2, "K/min": 2 / 60, "K/h": 2 / 3600},
    "time": {"s": 2, "min": 120, "h": 7200, "d": 172_800},
    "mass": {"kg": 2, "g": 2e-3, "mg": 2e-6},
    "length": {"m": 2, "cm": 0.02, "mm": 2e-3, "µm": 2e-6, "nm": 2e-9},
    "lattice_parameter": {"m": 2, "nm": 2e-9, "Å": 2e-10, "pm": 2e-12},
    "angle": {"rad": 2, "°": pi / 90},
    "density": {"kg/m³": 2, "g/cm³": 2000},
    "pressure": {"Pa": 2, "mbar": 200, "kPa": 2000, "bar": 2e5, "MPa": 2e6},
    "electric_current": {"A": 2, "mA": 2e-3},
    "voltage": {"V": 2, "mV": 2e-3},
    "magnetic_field": {"T": 2, "mT": 2e-3},
    "seebeck_coefficient": {"V/K": 2, "µV/K": 2e-6},
    # 1 mΩ·cm = 1e-3 Ω · 1e-2 m
    "electrical_resistivity": {"Ω·m": 2, "µΩ·m": 2e-6, "mΩ·cm": 2e-5, "µΩ·cm": 2e-8},
    "electrical_conductivity": {"S/m": 2, "S/cm": 200},
    # 1 µW/(cm·K²) = 1e-6 W / (1e-2 m·K²)
    "power_factor": {"W/(m·K²)": 2, "mW/(m·K²)": 2e-3, "µW/(cm·K²)": 2e-4},
    "thermal_conductivity": {"W/(m·K)": 2},
    "thermal_diffusivity": {"m²/s": 2, "cm²/s": 2e-4, "mm²/s": 2e-6},
    "specific_heat_capacity": {"J/(kg·K)": 2, "J/(g·K)": 2000},
    "hall_coefficient": {"m³/C": 2, "cm³/C": 2e-6},
    "carrier_concentration": {"m⁻³": 2, "cm⁻³": 2e6},
    "carrier_mobility": {"m²/(V·s)": 2, "cm²/(V·s)": 2e-4},
    # 1 eV = 1.602176634e-19 J, https://physics.nist.gov/cgi-bin/cuu/Value?evj
    "energy": {"J": 2, "eV": 3.204353268e-19, "meV": 3.204353268e-22},
}


async def test_every_unit_of_every_quantity_is_checked_here(session: AsyncSession) -> None:
    quantities = await session.scalars(select(Quantity).options(selectinload(Quantity.units)))

    stored = {
        quantity.code: {unit.symbol: unit.is_default for unit in quantity.units}
        for quantity in quantities
    }

    assert {code: set(units) for code, units in stored.items()} == {
        code: set(units) for code, units in TWO_IN_SI.items()
    }
    assert all(sum(units.values()) == 1 for units in stored.values()), "One default unit each"


@pytest.mark.parametrize("quantity", TWO_IN_SI)
async def test_conversion_there_and_back(session: AsyncSession, quantity: str) -> None:
    for symbol, expected in TWO_IN_SI[quantity].items():
        unit = await find_unit(session, quantity, symbol)

        assert to_si(Decimal(2), unit) == pytest.approx(expected, rel=1e-14, abs=0)
        for value in ("2", "0.2", "0.7", "15", "0.045", "-17.3", "1234.5"):
            there = to_si(Decimal(value), unit)
            # Exactly, because rounding noise would be shown.
            assert from_si(there, unit) == float(value)


@pytest.mark.parametrize("value", ["1e400", "1e-400", "NaN", "Infinity"])
async def test_value_beyond_double_precision_is_refused(session: AsyncSession, value: str) -> None:
    unit = await find_unit(session, "mass", "kg")

    with pytest.raises(ValueError, match="double precision"):
        to_si(Decimal(value), unit)


@pytest.mark.parametrize("quantity", TWO_IN_SI)
async def test_database_converts_parameter_values_alike(
    session: AsyncSession, quantity: str
) -> None:
    account = await make_account(session)
    workspace = await make_personal_workspace(session, account)
    series = await make_series(session, workspace, account)
    for symbol in TWO_IN_SI[quantity]:
        unit = await find_unit(session, quantity, symbol)
        parameter = await make_parameter(session, series, unit_id=unit.id)
        sample = await make_sample(session, series, {parameter: Decimal("0.045")})

        value_si = await session.scalar(
            select(SampleParameterValue.value_si).where(SampleParameterValue.sample_id == sample.id)
        )
        assert value_si == pytest.approx(to_si(Decimal("0.045"), unit), rel=1e-15, abs=0)


@pytest.mark.parametrize(
    ("quantity", "symbol"),
    [
        ("seebeck_coefficient", "µΩ·m"),
        ("temperature", "g"),
        ("mass", "Mg"),
        ("temperature", ""),
        ("temperature", "K\0"),
        ("Temperature", "K"),
        ("invented", "K"),
    ],
)
async def test_unit_that_does_not_fit_is_refused(
    session: AsyncSession, quantity: str, symbol: str
) -> None:
    with pytest.raises(UnitMismatchError):
        await find_unit(session, quantity, symbol)


@pytest.mark.parametrize(
    ("quantity", "typed", "symbol"),
    [
        ("seebeck_coefficient", "\u03bcV/K", "\u00b5V/K"),
        ("electrical_resistivity", "\u2126·m", "\u03a9·m"),
        ("temperature", "\u212a", "K"),
        ("lattice_parameter", "\u212b", "\u00c5"),
    ],
)
async def test_characters_that_look_the_same_name_one_unit(
    session: AsyncSession, quantity: str, typed: str, symbol: str
) -> None:
    assert (await find_unit(session, quantity, typed)).symbol == symbol
