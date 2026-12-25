import pytest
from pydantic import ValidationError

from sample_hub_api.app.settings import Settings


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
