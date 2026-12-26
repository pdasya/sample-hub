import pytest
from pydantic import ValidationError

from sample_hub_api.app import main
from sample_hub_api.app.settings import Settings
from sample_hub_api.shared.db.accounts import Provider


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
            ("ORCID_CLIENT_ID", "ORCID_CLIENT_SECRET"),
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
@pytest.mark.parametrize("connected", [[], ["google"], ["orcid"], ["google", "orcid"]])
def test_service_is_connected_only_with_its_settings(
    monkeypatch: pytest.MonkeyPatch, connected: list[str]
) -> None:
    for service in ("google", "orcid"):
        value = "invented" if service in connected else ""
        monkeypatch.setenv(f"SAMPLE_HUB_{service.upper()}_CLIENT_ID", value)
        monkeypatch.setenv(f"SAMPLE_HUB_{service.upper()}_CLIENT_SECRET", value)

    providers = main._configured_providers(Settings())  # pyright: ignore[reportCallIssue]

    assert [client.redirect_uri for client in providers.values()] == [
        f"https://hub.example.com/sign-in/{service}" for service in connected
    ]


@pytest.mark.usefixtures("required")
@pytest.mark.parametrize(
    ("sandbox", "issuer"), [("", "https://orcid.org"), ("true", "https://sandbox.orcid.org")]
)
def test_sandbox_of_orcid_is_used_only_on_request(
    monkeypatch: pytest.MonkeyPatch, sandbox: str, issuer: str
) -> None:
    monkeypatch.setenv("SAMPLE_HUB_ORCID_CLIENT_ID", "invented")
    monkeypatch.setenv("SAMPLE_HUB_ORCID_CLIENT_SECRET", "invented")
    monkeypatch.setenv("SAMPLE_HUB_ORCID_SANDBOX", sandbox)

    providers = main._configured_providers(Settings())  # pyright: ignore[reportCallIssue]

    orcid = providers[Provider.ORCID]
    assert orcid.issuers == {issuer}
    assert orcid.authorization_endpoint == f"{issuer}/oauth/authorize"
    assert orcid.token_endpoint == f"{issuer}/oauth/token"
