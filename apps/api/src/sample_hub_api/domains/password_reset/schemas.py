"""Requests and responses of resetting a password."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from sample_hub_api.shared.schemas import CodeText, EmailAddress, PasswordText, ResponseModel


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailAddress


class PasswordResetStarted(ResponseModel):
    """`id` names this reset in the next request. An address without an account gets one too."""

    id: UUID


class NewPassword(BaseModel):
    """The rules for the password are the ones of `SignUpRequest`."""

    model_config = ConfigDict(extra="forbid")

    code: CodeText
    password: PasswordText
