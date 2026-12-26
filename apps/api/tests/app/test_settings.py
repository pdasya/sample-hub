import pytest
from pydantic import ValidationError

from sample_hub_api.app import main
from sample_hub_api.app.settings import Settings


@pytest.fixture
def required(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "DATABASE_URL",
        "S3_ENDPOINT_URL",
        "S3_REGION",
        "S3_BUCKET",
        "SMTP_HOST",
        "EMAIL_FROM",
    ):
        monkeypatch.setenv(f"SAMPLE_HUB_{name}", "invented")
    monkeypatch.setenv("SAMPLE_HUB_S3_ACCESS_KEY_ID", "invented")
    monkeypatch.setenv("SAMPLE_HUB_S3_SECRET_ACCESS_KEY", "invented")

    monkeypatch.setenv("SAMPLE_HUB_WEB_URL", "https://hub.example.com")
    monkeypatch.setenv("SAMPLE_HUB_SMTP_PORT", "25")


@pytest.mark.usefixtures("required")
def test_session_cookie_is_secure_unless_told_otherwise(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SAMPLE_HUB_SESSION_COOKIE_SECURE", raising=False)

    assert Settings().session_cookie_secure  # pyright: ignore[reportCallIssue]


def test_error_about_a_missing_setting_shows_no_passwords(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SAMPLE_HUB_S3_BUCKET", raising=False)
    monkeypatch.setenv(
        "SAMPLE_HUB_DATABASE_URL", "postgresql+psycopg://user:invented-secret@db/hub"
    )
    monkeypatch.setenv("SAMPLE_HUB_S3_SECRET_ACCESS_KEY", "invented-secret")

    with pytest.raises(ValidationError) as error:
        Settings()  # pyright: ignore[reportCallIssue]

    assert "s3_bucket" in str(error.value)
    assert "invented-secret" not in str(error.value)


@pytest.mark.usefixtures("required")
@pytest.mark.parametrize(
    ("pair", "name"),
    [
        (pair, name)
        for pair in (
            ("SMTP_USERNAME", "SMTP_PASSWORD"),
            ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"),
        )
        for name in pair
    ],
)
def test_half_a_login_to_another_service_is_refused(
    monkeypatch: pytest.MonkeyPatch, pair: tuple[str, str], name: str
) -> None:
    for each in pair:
        monkeypatch.setenv(f"SAMPLE_HUB_{each}", "invented-secret" if each == name else "")

    with pytest.raises(ValidationError, match="Set both") as error:
        Settings()  # pyright: ignore[reportCallIssue]

    assert "invented-secret" not in str(error.value)


@pytest.mark.usefixtures("required")
@pytest.mark.parametrize("is_set", [True, False])
def test_google_is_connected_only_with_its_settings(
    monkeypatch: pytest.MonkeyPatch, is_set: bool
) -> None:
    for name in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):
        monkeypatch.setenv(f"SAMPLE_HUB_{name}", "invented" if is_set else "")

    providers = main._configured_providers(Settings())  # pyright: ignore[reportCallIssue]

    assert [client.redirect_uri for client in providers.values()] == (
        ["https://hub.example.com/sign-in/google"] if is_set else []
    )
