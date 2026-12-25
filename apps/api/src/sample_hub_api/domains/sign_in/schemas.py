"""Request of signing in."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from sample_hub_api.shared.db.accounts import EMAIL_MAX_LENGTH, EMAIL_PATTERN
from sample_hub_api.shared.schemas import PasswordText


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, max_length=EMAIL_MAX_LENGTH, pattern=EMAIL_PATTERN
        ),
    ]
    password: PasswordText
