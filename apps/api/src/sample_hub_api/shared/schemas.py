"""What the Pydantic models of several domains share."""

import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from sample_hub_api.shared.db.base import NAME_MAX_LENGTH


class ResponseModel(BaseModel):
    """Base of the models that the API returns.

    Marks fields with a default as required in OpenAPI, because a response always has them. Without
    it such a field is optional in the generated web types.
    """

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


def _check_name(name: str) -> str:
    # Control characters, halves of surrogate pairs, separators of lines and of paragraphs.
    if any(unicodedata.category(character) in {"Cc", "Cs", "Zl", "Zp"} for character in name):
        raise ValueError("Control characters are not allowed")
    return name


# One line of text, such as the name of a person or of a workspace. The database checks it as well.
NameText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
    AfterValidator(_check_name),
]


def _check_unicode(password: SecretStr) -> SecretStr:
    # JSON can hold half of a surrogate pair, which has no bytes to hash.
    try:
        password.get_secret_value().encode()
    except UnicodeEncodeError:
        raise ValueError("Not valid Unicode") from None
    return password


# Any password that can be hashed. The rules for a new one are in `domains/sign_up`.
PasswordText = Annotated[
    SecretStr, Field(min_length=1, max_length=1024), AfterValidator(_check_unicode)
]
