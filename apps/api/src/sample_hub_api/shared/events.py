"""Writing to the event log."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic_core import to_jsonable_python
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.events import Event

# An event can never be removed, so a secret written into one would stay there for good.
SECRET_FIELDS = frozenset({"password", "password_hash", "token", "token_hash"})


@dataclass(frozen=True, slots=True, kw_only=True)
class Change:
    """The changed fields of one object, by name. `old` is None if it was created, `new` if deleted.

    A changed secret is recorded with empty `old` and `new`: that it changed, but not its value.
    """

    kind: str
    id: UUID
    old: Mapping[str, object] | None
    new: Mapping[str, object] | None

    def __post_init__(self) -> None:
        if self.old is None and self.new is None:
            raise ValueError("A change needs an old or a new state")
        if self.old is not None and self.new is not None and self.old.keys() != self.new.keys():
            raise ValueError("The old and the new state must name the same fields")
        secrets = SECRET_FIELDS & {*(self.old or {}), *(self.new or {})}
        if secrets:
            raise ValueError(f"Secrets do not go into an event: {', '.join(sorted(secrets))}")

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "id": str(self.id),
            "old": to_jsonable_python(self.old),
            "new": to_jsonable_python(self.new),
        }


def record_event(
    session: AsyncSession,
    *,
    actor_id: UUID | None,
    action: str,
    changes: Sequence[Change],
    sample_ids: Iterable[UUID] = (),
) -> None:
    """Adds one event to the transaction of the change. The service commits both together.

    `actor_id` is the signed-in person, or None if the application acted by itself. `action` is
    `<kind>.<what happened>`, such as `account.renamed`. `sample_ids` names every sample whose
    history shows the event, also when the changed object is an attempt, a piece or a synthesis.
    """
    session.add(
        Event(
            actor_id=actor_id,
            action=action,
            changes=[change.to_json() for change in changes],
            sample_ids=list(dict.fromkeys(sample_ids)),
        )
    )
