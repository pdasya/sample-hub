# Services: transactions, simultaneous edits, loading

## Session

```python
# shared/db/session.py
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine(database_url: str) -> AsyncEngine:
    """`database_url` starts with `postgresql+psycopg://`."""
    return create_async_engine(database_url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # With the default, reading an attribute after commit() queries again and fails under async.
    return async_sessionmaker(engine, expire_on_commit=False)
```

```python
# shared/http/session.py
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessions() as session:
        yield session  # closing rolls back whatever was not committed
```

- `create_app()` builds the engine and `app.state.sessions` in the lifespan and closes the engine there. No engine at import time.
- The dependency is apart from `shared/db`, because a `worker.py` uses the database but must not import FastAPI.
- One session belongs to one request and one task. Never run two queries of one `AsyncSession` in `asyncio.gather`.
- Parsing a file or a fit does not run inside `async def`: it blocks every other request.

## One transaction per action

The service that the router calls commits once, at the end. A helper that another service calls only adds and flushes.

```python
# domains/samples/service.py
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.exc import StaleDataError

from shared.db.attempts import Attempt, Sample
from shared.events import Change, record_event


class EditConflictError(Exception):
    """The router turns it into `ApiError(409, "edit_conflict", …)`."""


class LabelTakenError(Exception):
    """Also 409, but with a code of its own, because the person has to do something else."""


async def rename_sample(
    session: AsyncSession, actor_id: UUID, sample_id: UUID, label: str, version: int
) -> Sample:
    sample = await session.get_one(Sample, sample_id)
    if sample.version != version:
        raise EditConflictError("The sample was changed by someone else")
    old = sample.label
    sample.label = label
    change = Change(kind="sample", id=sample_id, old={"label": old}, new={"label": label})
    record_event(
        session,
        actor_id=actor_id,
        action="sample.renamed",
        changes=[change],
        sample_ids=[sample_id],
    )
    try:
        await session.commit()
    except StaleDataError as error:
        await session.rollback()
        raise EditConflictError("The sample was changed by someone else") from error
    except IntegrityError as error:
        await session.rollback()
        raise LabelTakenError("The label is taken") from error
    return sample


async def set_main_attempt(session: AsyncSession, actor_id: UUID, attempt_id: UUID) -> None:
    attempt = await session.get_one(Attempt, attempt_id)
    # Every change of the main attempt of this sample waits here for the one before it.
    await session.scalars(select(Sample.id).where(Sample.id == attempt.sample_id).with_for_update())
    await session.refresh(attempt)
    if attempt.is_main:
        return
    previous = await session.scalar(
        update(Attempt)
        .where(
            Attempt.sample_id == attempt.sample_id, Attempt.step == attempt.step, Attempt.is_main
        )
        .values(is_main=False)
        .returning(Attempt.id)
    )
    attempt.is_main = True
    changes = [
        Change(kind="attempt", id=attempt_id, old={"is_main": False}, new={"is_main": True})
    ]
    if previous:
        changes.append(
            Change(kind="attempt", id=previous, old={"is_main": True}, new={"is_main": False})
        )
    record_event(
        session,
        actor_id=actor_id,
        action="attempt.main_changed",
        changes=changes,
        sample_ids=[attempt.sample_id],
    )
    await session.commit()


async def load_samples(session: AsyncSession) -> list[Sample]:
    """Two statements, whatever the number of samples."""
    query = select(Sample).options(selectinload(Sample.attempts)).order_by(Sample.label, Sample.id)
    return list(await session.scalars(query))
```

- **The router checks the right to do this before it calls the service,** through `shared/access/`.
- **`flush()`** when a generated `id` is needed before the commit.
- **Nothing slow between the first write and `commit()`:** no file store, email or calculation. Rows stay locked for that time. A file is stored before the transaction, a job is queued in it if the queue is in the same database, otherwise after the commit.
- **`IntegrityError` can mean several constraints.** If a service can break more than one, tell them apart by `error.orig.diag.constraint_name`.
- **A bulk action** changes all rows and adds one event with the list of samples.

## Simultaneous edits

| Case                                                      | Way                                                                                                                    |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Two people edit the same form                             | `version_id_col`. The API returns `version`, the change sends it back, a mismatch is 409. Nobody's edit is lost silently |
| Create something unique                                   | unique constraint and `IntegrityError`                                                                                 |
| Change that depends on the current value of one row       | one `UPDATE … WHERE … RETURNING`                                                                                       |
| Read several rows, decide, then write (main attempt)      | `with_for_update()` on the parent row, always locked in the same order                                                 |

SQLAlchemy checks the version only for changes of a loaded object. `update(Sample)` neither checks nor increases it, so do not use it for tables with a `version` that people edit.
