from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import PASSWORD, make_account_with_password


async def test_lists_quantities_with_their_units(
    client: AsyncClient, session: AsyncSession
) -> None:
    account = await make_account_with_password(session)
    await client.post("/api/session", json={"email": account.email, "password": PASSWORD})

    response = await client.get("/api/quantities")

    assert response.status_code == 200
    quantities = {quantity["code"]: quantity for quantity in response.json()}
    assert quantities["temperature"] == {
        "code": "temperature",
        "name": "Temperature",
        "units": ["K", "°C"],
        "default_unit": "K",
    }
    assert quantities["seebeck_coefficient"]["default_unit"] == "µV/K"


async def test_needs_a_signed_in_person(client: AsyncClient) -> None:
    response = await client.get("/api/quantities")

    assert (response.status_code, response.json()["code"]) == (401, "not_signed_in")
