"""The event log: what was changed, when and by whom.

The API may only read and add events. The migrations grant it no more than that.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Uuid, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import Base

ACTION_PATTERN = "^[a-z_]+[.][a-z_]+$"


class Event(Base):
    """One action, however many samples it changed. `shared/events.py` writes it."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(f"action ~ '{ACTION_PATTERN}'", name="action"),
        CheckConstraint("jsonb_typeof(changes) = 'array' AND changes <> '[]'", name="changes"),
        CheckConstraint("array_position(sample_ids, NULL) IS NULL", name="sample_ids"),
        Index(None, "actor_id"),
        # The history of one sample: `sample_ids @> ARRAY[id]`.
        Index(None, "sample_ids", postgresql_using="gin"),
    )

    # The database sets it, like the id: the API has no right to insert either.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Empty if no person did it. RESTRICT: with the account, the answer to "who" would be gone.
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    action: Mapped[str]
    changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Not foreign keys: the event stays when a sample is deleted for good.
    sample_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
