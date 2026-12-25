"""Request and response of signing in."""

from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)

from sample_hub_api.shared.db.accounts import EMAIL_MAX_LENGTH, EMAIL_PATTERN
from sample_hub_api.shared.schemas import ResponseModel


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, max_length=EMAIL_MAX_LENGTH, pattern=EMAIL_PATTERN
        ),
    ]
    password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]

    @field_validator("password")
    @classmethod
    def _is_text(cls, password: SecretStr) -> SecretStr:
        # JSON can hold half of a surrogate pair, which has no bytes to hash.
        try:
            password.get_secret_value().encode()
        except UnicodeEncodeError:
            raise ValueError("Not valid Unicode") from None
        return password


class CurrentAccount(ResponseModel):
    """The person who is signed in."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
