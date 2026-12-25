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

from sample_hub_api.shared.auth.passwords import normalize_password
from sample_hub_api.shared.db.accounts import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH
from sample_hub_api.shared.schemas import PasswordText, ResponseModel

PASSWORD_MIN_LENGTH = 15
_SEQUENCES = ("1234567890" * 3, "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")

# Narrower than what the database accepts. Mail programs read "(x)a@b.org" and "<a@b.org>" as
# a@b.org, and "=?utf-8?q?a?=@b.org" too, so with such spellings one mailbox would get past the
# limit on emails.
_ADDRESS_PATTERN = (
    r"^[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+)*"
    r"@[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)


def _is_predictable(password: str) -> bool:
    """Is one part repeated, such as "passwordpassword", or a piece of a well-known sequence."""
    text = password.lower()
    is_repeated = text in (text + text)[1:-1]
    return is_repeated or any(text in row or text[::-1] in row for row in _SEQUENCES)


def _check_name(name: str) -> str:
    # Control characters, halves of surrogate pairs, separators of lines and of paragraphs.
    if any(unicodedata.category(character) in {"Cc", "Cs", "Zl", "Zp"} for character in name):
        raise ValueError("Control characters are not allowed")
    return name


class SignUpRequest(BaseModel):
    """The password has at least 15 characters of any kind. It is not the email address, one part
    repeated, such as `passwordpassword`, or a sequence, such as `123456789012345`. Otherwise
    `details` has the code `weak_password`.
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
        text = normalize_password(password.get_secret_value())
        email = info.data.get("email")
        is_email = email is not None and text.lower() == email.lower()
        if len(text) < PASSWORD_MIN_LENGTH or is_email or _is_predictable(text):
            raise PydanticCustomError("weak_password", "The password does not follow the rules")
        return password


class SignUpStarted(ResponseModel):
    """`id` names this sign-up in the next requests. An address with an account gets one too."""

    id: UUID


class SignUpCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern="^[0-9]{6}$")]
