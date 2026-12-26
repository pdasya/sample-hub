"""The rules of quantities and units that the database keeps."""

from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from sqlalchemy import URL, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.shared.db.quantities import Quantity, Unit
from tests.factories import make_account, make_parameter, make_personal_workspace, make_series


@pytest.fixture
async def owner_session(owner_url: URL) -> AsyncIterator[AsyncSession]:
    """With the rights of the migrations, because the API can only read quantities and units."""
    engine = create_async_engine(owner_url, poolclass=NullPool)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def quantity(owner_session: AsyncSession) -> Quantity:
    quantity = Quantity(code="invented", name="Invented")
    owner_session.add(quantity)
    await owner_session.flush()
    return quantity


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"symbol": ""}, "units_symbol_check"),
        ({"symbol": "\u03bcV"}, "units_symbol_characters_check"),
        ({"symbol": "\u2126"}, "units_symbol_characters_check"),
        ({"si_factor": Decimal(0)}, "units_si_factor_check"),
        ({"si_factor": Decimal(-1)}, "units_si_factor_check"),
        ({"si_factor": Decimal("NaN")}, "units_si_factor_check"),
        ({"si_factor": Decimal("Infinity")}, "units_si_factor_check"),
        ({"si_offset": Decimal("NaN")}, "units_si_offset_check"),
        ({"symbol": "first"}, "units_quantity_id_symbol_key"),
        ({"is_default": True}, "units_default_key"),
    ],
)
async def test_database_refuses_a_wrong_unit(
    owner_session: AsyncSession, quantity: Quantity, values: dict[str, object], constraint: str
) -> None:
    owner_session.add(
        Unit(quantity_id=quantity.id, symbol="first", si_factor=Decimal(1), is_default=True)
    )
    await owner_session.flush()

    owner_session.add(
        Unit(**{"quantity_id": quantity.id, "symbol": "second", "si_factor": Decimal(2), **values})
    )
    with pytest.raises(IntegrityError, match=constraint):
        await owner_session.flush()


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"code": "Two words"}, "quantities_code_check"),
        ({"code": "temperature"}, "quantities_code_key"),
        ({"name": ""}, "quantities_name_check"),
    ],
)
async def test_database_refuses_a_wrong_quantity(
    owner_session: AsyncSession, values: dict[str, object], constraint: str
) -> None:
    owner_session.add(Quantity(**{"code": "invented", "name": "Invented", **values}))
    with pytest.raises(IntegrityError, match=constraint):
        await owner_session.flush()


async def test_unit_in_use_and_quantity_with_units_cannot_be_deleted(
    owner_session: AsyncSession, quantity: Quantity
) -> None:
    session = owner_session
    unit = Unit(quantity_id=quantity.id, symbol="invented", si_factor=Decimal(1))
    session.add(unit)
    await session.flush()
    account = await make_account(session)
    series = await make_series(session, await make_personal_workspace(session, account), account)
    await make_parameter(session, series, unit_id=unit.id)

    for row, constraint in (
        (unit, "series_parameters_unit_id_fkey"),
        (quantity, "units_quantity_id_fkey"),
    ):
        with pytest.raises(IntegrityError, match=constraint):
            async with session.begin_nested():
                await session.delete(row)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE units SET si_factor = 1000",
        "DELETE FROM units",
        "INSERT INTO quantities (code, name) VALUES ('invented', 'Invented')",
        "DELETE FROM quantities",
    ],
)
async def test_api_cannot_change_quantities_and_units(
    session: AsyncSession, statement: str
) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        await session.execute(text(statement))
