"""Requests and responses about invitations."""

from datetime import datetime
from enum import StrEnum, auto
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.schemas import EmailAddress, ResponseModel

InvitationState = Literal["open", "expired", "accepted", "declined", "revoked", "replaced"]


class NewInvitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailAddress
    role: Role


class OpenInvitation(ResponseModel):
    """`email_sent_at` is null until the mail server has taken the email.

    One that has expired stays in the list for 30 days, or until it is revoked or replaced.
    """

    id: UUID
    email: str
    role: Role
    invited_by_name: str
    created_at: datetime
    expires_at: datetime
    has_expired: bool
    email_sent_at: datetime | None


class InvitationDetails(ResponseModel):
    """`email` is the invited address: only an account with it can answer."""

    email: str
    workspace_name: str
    role: Role
    invited_by_name: str
    invited_by_email: str
    expires_at: datetime


class InvitationView(ResponseModel):
    """What the link in the email shows. `details` is null unless the state is `open`.

    `replaced` means that a newer invitation was sent to the same address.
    """

    state: InvitationState
    details: InvitationDetails | None


class Answer(StrEnum):
    ACCEPT = auto()
    DECLINE = auto()


class InvitationAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: Answer


class InvitationAnswered(ResponseModel):
    """`workspace_id` is the workspace that is open now, or null after declining."""

    workspace_id: UUID | None
