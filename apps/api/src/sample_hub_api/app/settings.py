"""Configuration, read from environment variables that start with SAMPLE_HUB_."""

from contextlib import AbstractAsyncContextManager
from typing import Literal, Self

from pydantic import HttpUrl, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from sample_hub_api.shared.email.mailer import Mailer, open_mailer


class Settings(BaseSettings):
    # Without hide_input_in_errors, the error about a missing setting prints the other ones,
    # passwords included.
    model_config = SettingsConfigDict(
        env_prefix="SAMPLE_HUB_", hide_input_in_errors=True, env_ignore_empty=True
    )

    database_url: SecretStr

    # Where people open the web app, for links in emails.
    web_url: HttpUrl

    # False only where the browser has no HTTPS: Safari refuses a Secure cookie on http://localhost.
    session_cookie_secure: bool = True

    s3_endpoint_url: str
    s3_region: str
    s3_bucket: str
    s3_access_key_id: str
    s3_secret_access_key: SecretStr

    smtp_host: str
    smtp_port: int
    # "none" sends passwords and emails in plain text, so it is only for a mail server on the same
    # machine.
    smtp_security: Literal["starttls", "tls", "none"] = "starttls"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    email_from: str

    # Without both, nobody can sign in with Google and the button is not shown.
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None

    # The same for ORCID. Its sandbox is only for trying things out: identifiers there belong to
    # other people than in the real one.
    orcid_client_id: str | None = None
    orcid_client_secret: SecretStr | None = None
    orcid_sandbox: bool = False

    @model_validator(mode="after")
    def _has_whole_smtp_login(self) -> Self:
        if (self.smtp_username is None) != (self.smtp_password is None):
            raise ValueError("Set both SAMPLE_HUB_SMTP_USERNAME and SAMPLE_HUB_SMTP_PASSWORD")
        return self

    @model_validator(mode="after")
    def _has_whole_google_client(self) -> Self:
        if (self.google_client_id is None) != (self.google_client_secret is None):
            raise ValueError(
                "Set both SAMPLE_HUB_GOOGLE_CLIENT_ID and SAMPLE_HUB_GOOGLE_CLIENT_SECRET"
            )
        return self

    @model_validator(mode="after")
    def _has_whole_orcid_client(self) -> Self:
        if (self.orcid_client_id is None) != (self.orcid_client_secret is None):
            raise ValueError(
                "Set both SAMPLE_HUB_ORCID_CLIENT_ID and SAMPLE_HUB_ORCID_CLIENT_SECRET"
            )
        return self


def open_configured_mailer(settings: Settings) -> AbstractAsyncContextManager[Mailer]:
    """For the API and the worker."""
    password = settings.smtp_password
    return open_mailer(
        host=settings.smtp_host,
        port=settings.smtp_port,
        security=settings.smtp_security,
        username=settings.smtp_username,
        password=password.get_secret_value() if password else None,
        sender=settings.email_from,
    )
