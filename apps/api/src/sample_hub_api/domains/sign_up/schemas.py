"""Requests and responses of signing up."""

from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    SecretStr,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from sample_hub_api.shared.auth.passwords import find_password_weakness
from sample_hub_api.shared.schemas import (
    CodeText,
    EmailAddress,
    NameText,
    PasswordText,
    ResponseModel,
)


class SignUpRequest(BaseModel):
    """The password has at least 15 characters of any kind. It is not the email address, one part
    repeated, such as `passwordpassword`, or a sequence, such as `123456789012345`. Otherwise
    `details` has the code `weak_password`. One that is on the list of common and leaked passwords
    has the code `known_password`.
    """

    model_config = ConfigDict(extra="forbid")

    name: NameText
    email: EmailAddress
    password: PasswordText

    @field_validator("password")
    @classmethod
    def _is_strong(cls, password: SecretStr, info: ValidationInfo) -> SecretStr:
        weakness = find_password_weakness(password.get_secret_value(), email=info.data.get("email"))
        if weakness is not None:
            raise PydanticCustomError(weakness.value, "The password does not follow the rules")
        return password


class SignUpStarted(ResponseModel):
    """`id` names this sign-up in the next requests. An address with an account gets one too."""

    id: UUID


class SignUpCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CodeText
