"""Workspaces. All data of samples belongs to one, and access is decided for each separately."""

from datetime import datetime, timedelta
from enum import StrEnum, auto
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.accounts import EMAIL_CHECK
from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin

INVITATION_LIFETIME = timedelta(days=7)


class Workspace(TimestampMixin, Base):
    """The API has no right to delete one, or to give a personal one to someone else."""

    __tablename__ = "workspaces"
    __table_args__ = (
        UniqueConstraint("personal_account_id"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint("(name IS NULL) = (personal_account_id IS NOT NULL)", name="shared_name"),
    )

    # Whose personal workspace it is. Empty for a shared one. RESTRICT: it holds the person's data.
    personal_account_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT")
    )

    # Empty for a personal one, which the web app names in its language. Two can have the same name.
    name: Mapped[str | None]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}

    @property
    def is_personal(self) -> bool:
        return self.personal_account_id is not None


class WorkspaceMember(TimestampMixin, Base):
    """A person in a shared workspace. The owner of a personal one has no row here."""

    __tablename__ = "workspace_members"
    __table_args__ = (
        UniqueConstraint("workspace_id", "account_id"),
        # The same names as `Role` in `shared/access/roles.py`.
        CheckConstraint("role IN ('owner', 'editor', 'viewer')", name="role"),
        Index(None, "account_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    role: Mapped[str]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


class InvitationOutcome(StrEnum):
    ACCEPTED = auto()
    DECLINED = auto()
    REVOKED = auto()
    # A newer invitation was sent to the same address.
    REPLACED = auto()


class Invitation(Base):
    """An email address that was invited into a shared workspace. Ended ones stay, so that the link
    in the email can say what happened.
    """

    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(EMAIL_CHECK, name="email"),
        # The same names as `Role` in `shared/access/roles.py`.
        CheckConstraint("role IN ('owner', 'editor', 'viewer')", name="role"),
        CheckConstraint(
            "outcome IN ('accepted', 'declined', 'revoked', 'replaced')", name="outcome"
        ),
        CheckConstraint("expires_at > created_at", name="expires_at"),
        Index(None, "workspace_id"),
        # Also counts how many a person has sent lately.
        Index(None, "invited_by_id", "created_at"),
    )

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    email: Mapped[str]
    role: Mapped[str]
    invited_by_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    # Empty until the mail server has taken the email.
    email_sent_at: Mapped[datetime | None]
    # Empty while nobody has answered or revoked it, also after it has expired.
    outcome: Mapped[InvitationOutcome | None] = mapped_column(Text)


Index(
    "invitations_open_key",
    Invitation.workspace_id,
    func.lower(Invitation.email),
    unique=True,
    postgresql_where=Invitation.outcome.is_(None),
)
