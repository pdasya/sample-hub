"""What the Pydantic models of several domains share."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr


class ResponseModel(BaseModel):
    """Base of the models that the API returns.

    Marks fields with a default as required in OpenAPI, because a response always has them. Without
    it such a field is optional in the generated web types.
    """

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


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
