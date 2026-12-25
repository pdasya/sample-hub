"""Configuration, read from environment variables that start with SAMPLE_HUB_."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Without hide_input_in_errors, the error about a missing setting prints the other ones,
    # passwords included.
    model_config = SettingsConfigDict(env_prefix="SAMPLE_HUB_", hide_input_in_errors=True)

    database_url: SecretStr

    s3_endpoint_url: str
    s3_region: str
    s3_bucket: str
    s3_access_key_id: str
    s3_secret_access_key: SecretStr
