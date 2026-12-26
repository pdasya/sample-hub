"""Workspaces. All data of samples belongs to one, and access is decided for each separately."""

from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import Base, TimestampMixin


class Workspace(TimestampMixin, Base):
    """The API has no right to delete one, or to give a personal one to someone else."""

    __tablename__ = "workspaces"
    __table_args__ = (UniqueConstraint("personal_account_id"),)

    # Whose personal workspace it is. Empty for a shared one. RESTRICT: it holds the person's data.
    personal_account_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="RESTRICT")
    )

    @property
    def is_personal(self) -> bool:
        return self.personal_account_id is not None
