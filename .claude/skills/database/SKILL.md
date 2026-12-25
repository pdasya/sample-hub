---
name: database
description: How Sample Hub writes PostgreSQL tables, SQLAlchemy models, queries, transactions and Alembic migrations. Use when adding or changing a table, column, constraint, index, relationship, query, service that saves data, or migration in `apps/api`, or when a query is slow or two people edit the same record.
---

# Database: PostgreSQL 18, SQLAlchemy 2.1, Alembic

`architecture` says what the data means and where the code goes. This skill says how the tables and queries are written. The names in the examples are invented, and the real tables come with their own tasks. Adapted from two guides, see `../THIRD_PARTY.md`.

The session is asynchronous, with the `psycopg` 3 driver, see "Database access" in `docs/architecture.md`.

The engine is in `shared/db/engine.py`, `Base` in `shared/db/base.py`, the first tables in `shared/db/accounts.py` and `shared/db/events.py`, and the migrations in `apps/api/migrations`. A new module with tables is also imported in `shared/db/tables.py`. The dependency that gives a route its session does not exist yet; the one in [references/services.md](references/services.md) is _proposed_.

| Task                                              | Read                                                 |
| ------------------------------------------------- | ---------------------------------------------------- |
| New table, column, constraint, index              | [references/models.md](references/models.md)         |
| Service that saves data, simultaneous edits, load | [references/services.md](references/services.md)     |
| Any migration                                     | [references/migrations.md](references/migrations.md) |

## Tables

- **Names** are lowercase `snake_case`, tables in the plural: `samples`, `series_steps`. A foreign key is `<singular>_id`, a second one to the same table gets its role: `confirmed_by_id`. A moment ends in `_at`, a boolean starts with `is_` or `has_`.
- **Key:** `id uuid DEFAULT uuidv7()`. A sample ID that people write on a vial is a separate column with a unique constraint, never the key.
- **Strings** are `text`. A limit on the length is a `CHECK`, not `varchar(n)`.
- **Measured and calculated values** are `double precision` in SI, with the unit in the column name (`temperature_k`), or with a reference to the quantity when the quantity is data. `numeric` is for values that must stay exactly as typed. Never `real`.
- **What a person or a file gave** is kept next to the converted value: the source value and the source unit.
- **Time** is `timestamptz`. A day without a time is `date`.
- **A closed list that only code interprets**, such as the state of an attempt, is `text` with a `CHECK`. Step types, quantities and units are rows, see `architecture`. No native `ENUM`.
- **`jsonb`** is for documents that are stored whole, such as the parameters of a module or the old and new values of an event. What is filtered, joined or checked is a column.

## Constraints

- **`NOT NULL` unless absence means something,** for example `confirmed_at` before confirmation. No empty string or `0` in place of "unknown".
- **The database holds every rule that one constraint can express:** unique, foreign key, `CHECK`, partial unique index. "Only one main attempt" is a partial unique index. Checking first and inserting afterwards lets two simultaneous requests through.
- **Every foreign key states `ondelete`.** `RESTRICT` by default. `CASCADE` only for rows that are part of the parent and hold no attempts, files, results or events. `SET NULL` only with a comment.
- **Every foreign key has an index,** unless it is the first column of another one. Any other index names the query it serves.
- **Deleting:** what goes to the trash gets `deleted_at`, and every query for it filters on that. Other tables get no `deleted_at` in advance. Attempts and results are not deleted to correct them: a new one is added.

## Events

- The service writes the event, not a trigger: only the service knows who acted and which bulk action it was.
- `record_event()` in `shared/events.py` adds the event, and the service commits it together with the change. Read the old values before changing them. Never add an `Event` directly: the helper refuses secrets and a change whose old and new fields differ.
- `sample_ids` names every sample whose history shows the event. For an attempt, a piece or a shared synthesis these are the samples it belongs to; for a crystal that moves, both samples.
- The events table is append-only. The role of the application, `sample_hub_api`, may only read and add events, without their time and ID, and does not own the table. Migrations run as another role.
- An event outlives what it describes. It keeps the ID of a sample as a plain value without a foreign key.
- Setting or changing a secret is recorded with empty `old` and `new`.

## Queries

- **A query for a list has a fixed number of statements,** whatever the number of samples. Relationships are declared with `lazy="raise"` and loaded explicitly: `selectinload` for many, `joinedload` for one.
- **SQL is built by SQLAlchemy** or has bound parameters. Never an f-string with a value.
- **`LIMIT` needs an `ORDER BY` that ends in `id`.** Long lists continue after the last row (`WHERE (created_at, id) < (…)`), not with `OFFSET`.
- **`EXISTS` for "has any",** instead of a join followed by `DISTINCT`.
- **A slow query** is measured with `EXPLAIN (ANALYZE, BUFFERS)` on a series of realistic size before an index is added. `ANALYZE` executes the statement, so a write is measured inside a transaction that is rolled back.

## Before the pull request

- [ ] The change and its event are in one transaction, with one `commit()`.
- [ ] The migration was read line by line, and `alembic upgrade head` and `alembic check` pass on an empty database.
- [ ] `docs/database.md` describes the new state of the tables, see the `documentation` skill.
- [ ] Every new constraint has a test that breaks it, see the `testing` skill.
- [ ] No list loads its rows one by one.
