"""Workspaces. All data of samples belongs to one, and access is decided for each separately."""

from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin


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
