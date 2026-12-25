# API tests

The tests are `async` and run with the pytest plugin of AnyIO, which FastAPI installs anyway. `anyio_mode = "auto"` in the root `pyproject.toml` makes a marker on each test unnecessary.

## Fixtures

They are in `apps/api/tests/conftest.py`:

| Fixture        | Gives                                                                                      |
| -------------- | ------------------------------------------------------------------------------------------ |
| `database_url` | An empty database, created for this run and dropped after it                               |
| `session`      | An `AsyncSession` in a transaction that is rolled back, also after `commit()` in a service |
| `app`          | A new application                                                                          |
| `client`       | An `httpx2.AsyncClient` that calls `app` without a network                                 |

- `TEST_DATABASE_URL` names a PostgreSQL 18 server and a role that may create databases. The database named in it is never changed, so it can be the server of `pnpm dev:api`.
- The database has no tables yet. The task that adds the first migration runs `alembic upgrade head` in `database_url` and adds it with `alembic check`, on an empty database, to the Python job in `.github/workflows/ci.yml`, and the task that adds the session dependency overrides it in `client` with `session`:

```python
config = Config("apps/api/alembic.ini")
url = database_url.render_as_string(hide_password=False)  # str(url) replaces the password with ***
config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
command.upgrade(config, "head")

app.dependency_overrides[get_session] = lambda: session
```

- `ASGITransport` does not run the lifespan of the application. What the lifespan creates is replaced through `dependency_overrides`.
- The session of the test and of the route is the same object, so a changed row can be stale in it. Read it back with `await session.refresh(row)`, or select the column.

## Factories

Plain functions with defaults, and `flush()` instead of `commit()`:

```python
# tests/factories.py
from itertools import count
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.attempts import Attempt, Sample

_numbers = count(1)


async def make_sample(session: AsyncSession, **values: Any) -> Sample:
    sample = Sample(**{"label": f"INVENTED-{next(_numbers):03}", **values})
    session.add(sample)
    await session.flush()
    return sample


async def make_attempt(session: AsyncSession, sample: Sample, **values: Any) -> Attempt:
    attempt = Attempt(**{"sample_id": sample.id, "step": "annealing", **values})
    session.add(attempt)
    await session.flush()
    return attempt
```

## Service and constraint

```python
# tests/domains/samples/test_service.py
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from domains.samples import service
from shared.db.events import Event
from tests.factories import make_attempt, make_sample


async def test_rename_writes_one_event(session: AsyncSession) -> None:
    sample, actor_id = await make_sample(session, label="INVENTED-A"), uuid4()

    await service.rename_sample(session, actor_id, sample.id, "INVENTED-B", sample.version)

    events = (await session.scalars(select(Event))).all()
    assert [(e.actor_id, e.action) for e in events] == [(actor_id, "sample.renamed")]
    assert (events[0].changes["old"], events[0].changes["new"]) == ("INVENTED-A", "INVENTED-B")


async def test_rename_to_a_taken_label_changes_nothing(session: AsyncSession) -> None:
    await make_sample(session, label="INVENTED-A")
    sample = await make_sample(session, label="INVENTED-B")
    await session.commit()  # ends the savepoint, so that the rollback in the service keeps the rows

    with pytest.raises(service.ConflictError):
        await service.rename_sample(session, uuid4(), sample.id, "INVENTED-A", sample.version)

    await session.refresh(sample)
    assert sample.label == "INVENTED-B"
    assert (await session.scalars(select(Event))).all() == []


async def test_database_refuses_a_second_main_attempt(session: AsyncSession) -> None:
    sample = await make_sample(session)
    await make_attempt(session, sample, is_main=True)

    with pytest.raises(IntegrityError, match="attempts_main_key"):
        await make_attempt(session, sample, is_main=True)


@contextmanager
def count_statements(session: AsyncSession) -> Iterator[list[str]]:
    statements: list[str] = []
    connection = session.get_bind()

    def record(_conn, _cursor, statement: str, *_rest) -> None:  # type: ignore[no-untyped-def]
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", record)


@pytest.mark.parametrize("number", [2, 20])
async def test_list_does_not_query_each_sample(session: AsyncSession, number: int) -> None:
    for _ in range(number):
        await make_attempt(session, await make_sample(session))
    await session.commit()
    session.expunge_all()

    with count_statements(session) as statements:
        samples = await service.load_samples(session)

    assert len(samples) == number
    assert len([s for s in statements if s.startswith("SELECT")]) == 2
```

A match on the name of the constraint proves that the right one refused the row, not another.

## Every route checks access

The name of the dependency comes with [issue #29](https://github.com/pdasya/sample-hub/issues/29).

```python
# tests/test_access.py
from collections.abc import Iterator

from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import iter_route_contexts

from app.main import create_app
from shared.access import require_access

PUBLIC = {
    ("GET", "/api/docs"),
    ("GET", "/docs/oauth2-redirect"),
    ("GET", "/api/openapi.json"),
    ("POST", "/api/session"),
}


def _calls(dependant: Dependant | None) -> Iterator[object]:
    if dependant is None:
        return
    yield dependant.call
    for child in dependant.dependencies:
        yield from _calls(child)


def unprotected_routes(app: FastAPI) -> set[tuple[str, str | None]]:
    return {
        (method, route.path)
        for route in iter_route_contexts(app.routes)
        if require_access not in _calls(getattr(route, "dependant", None))
        for method in (route.methods or {"ANY"}) - {"HEAD"}
    }


def test_only_public_routes_lack_an_access_check() -> None:
    assert unprotected_routes(create_app()) == PUBLIC
```

- `app.routes` alone is not enough: in the installed FastAPI (0.168) it holds an included router as one entry, without its routes. A loop over `APIRoute` in it finds nothing and passes. `iter_route_contexts` goes inside.
- Comparing with `==` also fails when a public route disappears or gets a check, so the list stays true.
- The test proves that a check runs, not that it is the right one. The 403 and 404 tests of each route do that.

## Migrations

```python
# tests/test_migrations.py
from alembic import command
from alembic.config import Config
from sqlalchemy import URL


def test_migrations_match_the_models(database_url: URL) -> None:
    config = Config("apps/api/alembic.ini")
    url = database_url.render_as_string(hide_password=False)
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.check(config)
```

`check` does not see every difference, for example a new `CHECK`. The constraint tests cover those.
