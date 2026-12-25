"""Requests and responses of signing up."""

import unicodedata
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    SecretStr,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from sample_hub_api.shared.db.accounts import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH
from sample_hub_api.shared.schemas import PasswordText, ResponseModel

PASSWORD_MIN_LENGTH = 10

# Narrower than what the database accepts. Mail programs read "(x)a@b.org" and "<a@b.org>" as
# a@b.org, and "=?utf-8?q?a?=@b.org" too, so with such spellings one mailbox would get past the
# limit on emails.
_ADDRESS_PATTERN = (
    r"^[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+)*"
    r"@[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)


def _check_name(name: str) -> str:
    # Control characters, halves of surrogate pairs, separators of lines and of paragraphs.
    if any(unicodedata.category(character) in {"Cc", "Cs", "Zl", "Zp"} for character in name):
        raise ValueError("Control characters are not allowed")
    return name


class SignUpRequest(BaseModel):
    """The password has at least 10 characters, with a digit, an upper-case and a lower-case letter,
    and is not the email address. Otherwise `details` has the code `weak_password`.
    """

    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
        AfterValidator(_check_name),
    ]
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, max_length=EMAIL_MAX_LENGTH, pattern=_ADDRESS_PATTERN
        ),
    ]
    password: PasswordText

    @field_validator("password")
    @classmethod
    def _is_strong(cls, password: SecretStr, info: ValidationInfo) -> SecretStr:
        text = password.get_secret_value()
        email = info.data.get("email")
        if (
            len(text) < PASSWORD_MIN_LENGTH
            or not any(character.isdigit() for character in text)
            or not any(character.isupper() for character in text)
            or not any(character.islower() for character in text)
            or (email is not None and text.lower() == email.lower())
        ):
            raise PydanticCustomError("weak_password", "The password does not follow the rules")
        return password


class SignUpStarted(ResponseModel):
    """`id` names this sign-up in the next requests. An address with an account gets one too."""

    id: UUID


class SignUpCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern="^[0-9]{6}$")]
