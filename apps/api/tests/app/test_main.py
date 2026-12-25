from httpx2 import AsyncClient

from sample_hub_api.app.main import DOCS_PATH, OPENAPI_PATH


async def test_api_description_is_served_under_the_api_prefix(client: AsyncClient) -> None:
    description = await client.get(OPENAPI_PATH)
    docs = await client.get(DOCS_PATH)

    assert description.status_code == 200
    assert description.json()["info"]["title"] == "Sample Hub API"
    assert docs.status_code == 200
    assert OPENAPI_PATH in docs.text
