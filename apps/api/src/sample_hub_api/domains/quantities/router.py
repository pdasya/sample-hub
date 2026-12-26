"""Route for the quantities that Sample Hub knows."""

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from sample_hub_api.domains.quantities.schemas import QuantitySummary
from sample_hub_api.shared.db.quantities import Quantity
from sample_hub_api.shared.http.session import DatabaseSession
from sample_hub_api.shared.http.sign_in import SignedInAccount

router = APIRouter(prefix="/quantities", tags=["quantities"])


@router.get("")
async def list_quantities(_: SignedInAccount, session: DatabaseSession) -> list[QuantitySummary]:
    """All quantities with their units. They are the same in every workspace."""
    quantities = await session.scalars(
        select(Quantity).options(selectinload(Quantity.units)).order_by(Quantity.id)
    )
    return [
        QuantitySummary(
            code=quantity.code,
            name=quantity.name,
            units=[unit.symbol for unit in quantity.units],
            default_unit=next(unit.symbol for unit in quantity.units if unit.is_default),
        )
        for quantity in quantities
    ]
