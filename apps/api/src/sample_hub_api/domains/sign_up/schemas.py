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

from sample_hub_api.shared.auth.passwords import is_weak_password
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
    `details` has the code `weak_password`.
    """

    model_config = ConfigDict(extra="forbid")

    name: NameText
    email: EmailAddress
    password: PasswordText

    @field_validator("password")
    @classmethod
    def _is_strong(cls, password: SecretStr, info: ValidationInfo) -> SecretStr:
        if is_weak_password(password.get_secret_value(), email=info.data.get("email")):
            raise PydanticCustomError("weak_password", "The password does not follow the rules")
        return password


class SignUpStarted(ResponseModel):
    """`id` names this sign-up in the next requests. An address with an account gets one too."""

    id: UUID


class SignUpCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CodeText
