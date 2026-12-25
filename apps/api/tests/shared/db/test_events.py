from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.events import Event
from tests.factories import make_account


def event(**values: Any) -> Event:
    change: dict[str, Any] = {"kind": "sample", "id": str(uuid4()), "old": None, "new": {}}
    return Event(**{"action": "sample.added", "changes": [change], "sample_ids": [], **values})


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE events SET action = 'sample.changed'",
        "UPDATE events SET created_at = now()",
        "DELETE FROM events",
        "TRUNCATE events",
        "DROP TABLE events",
        "ALTER TABLE events DISABLE TRIGGER ALL",
        "INSERT INTO events (action, changes, sample_ids, created_at)"
        " VALUES ('sample.added', '[{}]', '{}', '2020-01-01')",
    ],
)
async def test_api_cannot_change_delete_or_backdate_events(
    session: AsyncSession, statement: str
) -> None:
    session.add(event())
    await session.flush()

    with pytest.raises(ProgrammingError, match="permission denied|must be owner"):
        await session.execute(text(statement))


async def test_account_that_did_something_cannot_be_deleted(session: AsyncSession) -> None:
    account = await make_account(session)
    session.add(event(actor_id=account.id))
    await session.flush()

    await session.delete(account)
    with pytest.raises(IntegrityError, match="events_actor_id_fkey"):
        await session.flush()


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"action": "Renamed the sample"}, "events_action_check"),
        ({"changes": []}, "events_changes_check"),
        ({"changes": {"old": 1, "new": 2}}, "events_changes_check"),
        ({"sample_ids": [None]}, "events_sample_ids_check"),
    ],
)
async def test_database_refuses_a_malformed_event(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    session.add(event(**values))

    with pytest.raises(IntegrityError, match=constraint):
        await session.flush()
