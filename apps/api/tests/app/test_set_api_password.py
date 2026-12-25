import psycopg
import pytest

from sample_hub_api.app.set_api_password import set_api_password

UNREACHABLE = "postgresql+psycopg://invented@invented.example.com/hub"


@pytest.mark.parametrize("user", ["sample_hub:invented-secret", "sample_hub_api"])
def test_refuses_another_role_or_no_password(user: str) -> None:
    with pytest.raises(SystemExit, match="must name the role sample_hub_api") as error:
        set_api_password(f"postgresql+psycopg://{user}@localhost/hub", UNREACHABLE)

    assert "invented-secret" not in str(error.value)


def test_failed_connection_does_not_quote_the_password_of_the_owner() -> None:
    # Nothing listens on port 1. libpq refuses an address with a space in it and quotes that part.
    owner_url = "postgresql+psycopg://invented:invented%20secret@127.0.0.1:1/hub"

    with pytest.raises(psycopg.OperationalError) as error:
        set_api_password("postgresql+psycopg://sample_hub_api:x@127.0.0.1:1/hub", owner_url)

    assert "invented secret" not in str(error.value)
