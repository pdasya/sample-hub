"""Configuration, read from environment variables that start with SAMPLE_HUB_."""

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Without hide_input_in_errors, the error about a missing setting prints the other ones,
    # passwords included.
    model_config = SettingsConfigDict(env_prefix="SAMPLE_HUB_", hide_input_in_errors=True)

    database_url: SecretStr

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
