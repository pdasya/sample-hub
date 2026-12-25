# Migrations

A table and its migration come in the same pull request.

```sh
export SAMPLE_HUB_MIGRATION_DATABASE_URL=postgresql+psycopg://sample_hub:sample_hub@localhost:5432/sample_hub
uv run alembic -c apps/api/alembic.ini upgrade head
uv run alembic -c apps/api/alembic.ini revision --autogenerate -m "Add attempts"
uv run alembic -c apps/api/alembic.ini upgrade head
uv run alembic -c apps/api/alembic.ini check
```

Autogenerate compares the models with the database, so the database is brought up to date first. `pnpm db:migrate` is the same `upgrade head` with the local address. It then also gives the role of the API its password, without which the API cannot sign in to a new database.

## Read what autogenerate wrote

It compares names and types and does not know what you meant:

- **A renamed column or table becomes drop and add, which deletes the data.** Write `op.alter_column(..., new_column_name=...)` yourself.
- **A new or changed `CHECK` on an existing table and a changed condition of a partial index are not noticed,** and `alembic check` passes too (tried with Alembic 1.20.1). Write the change by hand and test the constraint.
- **A changed server default** is noticed only with `compare_server_default=True` in `migrations/env.py`. It is set.
- **Grants, functions and data** are never generated.

## Rules

- **A migration on `main` is never edited.** The correction is a new migration.
- **No model imports in a migration.** Models change, the migration must not. Use `op.execute()` or `sa.table()` with the columns it needs.
- **`downgrade()` works or raises** with the reason why the step cannot be undone. It never silently drops measured data.
- **A new table needs a grant,** or the API cannot read it: `op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON samples TO sample_hub_api")`. Leave out what the API must never do. The tests run with the rights of the API, so a missing grant fails there. `downgrade()` needs a `REVOKE` only for tables it does not drop.
- **Two heads** after merging `main`: change `down_revision` of the migration that is not merged yet. No merge revisions.
- **Migrations run as their own step** before the new version starts, as the role that owns the tables. Never when the application starts.
- **Reference rows** that the application cannot work without, such as the built-in quantities and units, are inserted by a migration.
- **Anything that converts or removes stored values** keeps the source value and says in the pull request which rows change and how that was checked. Never convert units in place without the old value.

## Tables that already hold data

Local development and an empty database need none of this. Once people work in Sample Hub:

- Start with `op.execute("SET lock_timeout = '5s'")`: better a failed migration than a blocked application.
- A new required column is added nullable or with a default, filled, and then made `NOT NULL`.
- A rename, a split or a new type takes several releases: add the new column, write both, copy, read the new one, drop the old one.
- A new constraint is added with `NOT VALID` and checked afterwards with `VALIDATE CONSTRAINT`.
- An index on a large table is built with `postgresql_concurrently=True` inside `op.get_context().autocommit_block()`.
