import pytest

from sample_hub_api.app.set_api_password import set_api_password

UNREACHABLE = "postgresql+psycopg://invented@invented.example.com/hub"


@pytest.mark.parametrize("user", ["sample_hub:invented-secret", "sample_hub_api"])
def test_refuses_another_role_or_no_password(user: str) -> None:
    with pytest.raises(SystemExit, match="must name the role sample_hub_api") as error:
        set_api_password(f"postgresql+psycopg://{user}@localhost/hub", UNREACHABLE)

    assert "invented-secret" not in str(error.value)
