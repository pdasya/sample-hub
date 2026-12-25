"""Writing to the event log."""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic_core import from_json, to_json
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.events import ACTION_PATTERN, Event

# An event can never be removed, so a secret written into one would stay there for good.
SECRET_FIELDS = frozenset({"password", "password_hash", "token", "token_hash"})


def _names(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        for name, nested in value.items():
            yield name.lower()
            yield from _names(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _names(nested)


def _to_json(state: Mapping[str, object] | None) -> Any:
    # JSON has no NaN and no infinity. As text they stay visible, null would hide them.
    return from_json(to_json(state, inf_nan_mode="strings", bytes_mode="hex"))


@dataclass(frozen=True, slots=True, kw_only=True)
class Change:
    """The changed fields of one object, by name. `old` is None if it was created, `new` if deleted.

    A changed secret is recorded with empty `old` and `new`: that it changed, but not its value.
    Only the names in SECRET_FIELDS are refused, so a secret under another name must be left out.

    The database sets the id of a new object, so call `flush()` before describing it.
    """

    kind: str
    id: UUID
    old: Mapping[str, object] | None
    new: Mapping[str, object] | None

    def __post_init__(self) -> None:
        # mypy does not see that a row has no id before the flush.
        if not isinstance(self.id, UUID):
            raise TypeError("A change needs the id of its object. Call flush() before it")
        # Converted here, so that later changes of a list do not reach the old state, and the names
        # below are the ones that are stored.
        object.__setattr__(self, "old", _to_json(self.old))
        object.__setattr__(self, "new", _to_json(self.new))
        if self.old is None and self.new is None:
            raise ValueError("A change needs an old or a new state")
        if self.old is not None and self.new is not None and self.old.keys() != self.new.keys():
            raise ValueError("The old and the new state must name the same fields")
        secrets = SECRET_FIELDS & {*_names(self.old), *_names(self.new)}
        if secrets:
            raise ValueError(f"Secrets do not go into an event: {', '.join(sorted(secrets))}")

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "id": str(self.id),
            "old": self.old,
            "new": self.new,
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

    `actor_id` is the signed-in person, or None if the application acted by itself. Someone who
    signs up is the actor too: until `flush()`, the id of the new account is None as well. `action`
    is `<kind>.<what happened>`, such as `account.renamed`. `sample_ids` names every sample whose
    history shows the event, also when the changed object is an attempt, a piece or a synthesis.

    An action that changed nothing is no event, so `changes` cannot be empty.
    """
    # The database checks both too, but it quotes the refused row, values included, in its log.
    if not re.fullmatch(ACTION_PATTERN, action):
        raise ValueError(f"Not an action such as account.renamed: {action!r}")
    if not changes:
        raise ValueError("An event needs at least one change")
    session.add(
        Event(
            actor_id=actor_id,
            action=action,
            changes=[change.to_json() for change in changes],
            sample_ids=list(dict.fromkeys(sample_ids)),
        )
    )
