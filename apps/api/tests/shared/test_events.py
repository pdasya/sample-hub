from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.db.accounts import Account
from sample_hub_api.shared.db.events import Event
from sample_hub_api.shared.events import Change, record_event
from tests.factories import make_account


@dataclass
class SignIn:
    password_hash: str


def renamed(account: Account, new_name: str) -> Change:
    return Change(kind="account", id=account.id, old={"name": account.name}, new={"name": new_name})


async def test_event_says_who_changed_what_and_when(session: AsyncSession) -> None:
    account = await make_account(session, name="Invented Before")

    change = renamed(account, "Invented After")
    account.name = "Invented After"
    record_event(session, actor_id=account.id, action="account.renamed", changes=[change])
    await session.commit()

    event = (await session.scalars(select(Event))).one()
    await session.refresh(event)
    assert (event.actor_id, event.action) == (account.id, "account.renamed")
    assert event.changes == [
        {
            "kind": "account",
            "id": str(account.id),
            "old": {"name": "Invented Before"},
            "new": {"name": "Invented After"},
        }
    ]
    assert event.created_at == await session.scalar(select(func.now()))


async def test_refused_event_takes_the_change_with_it(session: AsyncSession) -> None:
    account = await make_account(session, name="Invented Before")
    await session.commit()

    change = renamed(account, "Invented After")
    account.name = "Invented After"
    record_event(session, actor_id=uuid4(), action="account.renamed", changes=[change])
    with pytest.raises(IntegrityError, match="events_actor_id_fkey"):
        await session.commit()
    await session.rollback()

    await session.refresh(account)
    assert account.name == "Invented Before"


async def test_refused_change_takes_the_event_with_it(session: AsyncSession) -> None:
    account = await make_account(session)
    await session.commit()

    record_event(
        session, actor_id=account.id, action="account.renamed", changes=[renamed(account, "")]
    )
    await session.flush()
    account.name = ""
    with pytest.raises(IntegrityError, match="accounts_name_check"):
        await session.commit()
    await session.rollback()

    assert await session.scalar(select(func.count()).select_from(Event)) == 0


async def test_bulk_action_is_one_event_found_from_each_sample(session: AsyncSession) -> None:
    sample_ids = [uuid4() for _ in range(3)]
    changes = [
        Change(kind="sample", id=sample_id, old={"place": None}, new={"place": f"Invented {n}"})
        for n, sample_id in enumerate(sample_ids)
    ]

    record_event(
        session,
        actor_id=None,
        action="sample.moved",
        changes=changes,
        sample_ids=[*sample_ids, sample_ids[0]],
    )
    await session.commit()

    async def history(sample_id: UUID) -> list[Event]:
        return list(
            await session.scalars(select(Event).where(Event.sample_ids.contains([sample_id])))
        )

    (event,) = await history(sample_ids[0])
    await session.refresh(event)
    assert event.sample_ids == sample_ids
    assert [change["new"]["place"] for change in event.changes] == [
        "Invented 0",
        "Invented 1",
        "Invented 2",
    ]
    assert await history(sample_ids[2]) == [event]
    assert await history(uuid4()) == []


async def test_values_come_back_as_they_were(session: AsyncSession) -> None:
    piece_id = uuid4()
    new = {
        "temperature_k": 0.1 + 0.2,
        "piece_id": piece_id,
        "finished_at": datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
        "seebeck_v_per_k": float("nan"),
        "file_sha256": b"\xff\x00",
    }

    record_event(
        session,
        actor_id=None,
        action="attempt.added",
        changes=[Change(kind="attempt", id=uuid4(), old=None, new=new)],
    )
    await session.commit()

    event = (await session.scalars(select(Event))).one()
    await session.refresh(event)
    assert event.changes[0]["old"] is None
    assert event.changes[0]["new"] == {
        # Every digit: the log must not round a measured value.
        "temperature_k": 0.30000000000000004,
        "piece_id": str(piece_id),
        "finished_at": "2026-01-02T03:04:00Z",
        "seebeck_v_per_k": "NaN",
        "file_sha256": "ff00",
    }


@pytest.mark.parametrize(
    "new",
    [
        {"password_hash": "invented-secret"},
        {"Password_Hash": "invented-secret"},
        {"sign_in": [{"password_hash": "invented-secret"}]},
        {"sign_in": SignIn(password_hash="invented-secret")},
    ],
)
def test_secret_is_refused_without_quoting_it(new: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="password_hash") as error:
        Change(kind="account", id=uuid4(), old=None, new=new)

    assert "invented-secret" not in str(error.value)


@pytest.mark.parametrize(
    ("old", "new"), [(None, None), ({"name": "Invented"}, {"email": "a@example.com"})]
)
def test_change_needs_comparable_states(
    old: dict[str, object] | None, new: dict[str, object] | None
) -> None:
    with pytest.raises(ValueError):
        Change(kind="account", id=uuid4(), old=old, new=new)


@pytest.mark.parametrize(
    ("action", "changes"),
    [
        ("Renamed the account", [Change(kind="account", id=uuid4(), old=None, new={})]),
        ("account.renamed", []),
    ],
)
async def test_malformed_event_is_refused_before_it_is_sent(
    session: AsyncSession, action: str, changes: list[Change]
) -> None:
    with pytest.raises(ValueError):
        record_event(session, actor_id=None, action=action, changes=changes)

    assert not session.new


def test_new_object_without_an_id_is_refused() -> None:
    account = Account(name="Invented Person", email="person@example.com")

    with pytest.raises(TypeError, match="flush"):
        Change(kind="account", id=account.id, old=None, new={"name": account.name})


def test_old_state_does_not_follow_later_changes() -> None:
    tags = ["invented-a"]
    change = Change(kind="sample", id=uuid4(), old={"tags": tags}, new={"tags": ["invented-b"]})

    tags.append("invented-c")

    assert change.to_json()["old"] == {"tags": ["invented-a"]}
