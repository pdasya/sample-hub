"""What the Pydantic models of several domains share."""

import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from sample_hub_api.shared.db.accounts import EMAIL_MAX_LENGTH
from sample_hub_api.shared.db.base import NAME_MAX_LENGTH


class ResponseModel(BaseModel):
    """Base of the models that the API returns.

    Marks fields with a default as required in OpenAPI, because a response always has them. Without
    it such a field is optional in the generated web types.
    """

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


def check_one_line(text: str) -> str:
    # Control characters, halves of surrogate pairs, separators of lines and of paragraphs.
    if any(unicodedata.category(character) in {"Cc", "Cs", "Zl", "Zp"} for character in text):
        raise ValueError("Control characters are not allowed")
    return text


# One line of text, such as the name of a person or of a workspace. The database checks it as well.
NameText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
    AfterValidator(check_one_line),
]


def _check_unicode(password: SecretStr) -> SecretStr:
    # JSON can hold half of a surrogate pair, which has no bytes to hash.
    try:
        password.get_secret_value().encode()
    except UnicodeEncodeError:
        raise ValueError("Not valid Unicode") from None
    return password


# Any password that can be hashed. A new one also has to pass `find_password_weakness()`.
PasswordText = Annotated[
    SecretStr, Field(min_length=1, max_length=1024), AfterValidator(_check_unicode)
]

# Narrower than what the database accepts. Mail programs read "(x)a@b.org" and "<a@b.org>" as
# a@b.org, and "=?utf-8?q?a?=@b.org" too, so with such spellings one mailbox would get past the
# limit on emails.
_ADDRESS_PATTERN = (
    r"^[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=^_`{|}~-]+)*"
    r"@[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)
# An address that an email is sent to.
EmailAddress = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=EMAIL_MAX_LENGTH, pattern=_ADDRESS_PATTERN),
]

CodeText = Annotated[str, StringConstraints(strip_whitespace=True, pattern="^[0-9]{6}$")]
