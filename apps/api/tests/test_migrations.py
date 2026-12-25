from pathlib import Path

import psycopg
import pytest
from alembic import command
from sqlalchemy import URL

from tests.conftest import alembic_config, new_database

ADD_LOCAL_ACCOUNT = Path(__file__).parents[3] / "scripts" / "add-local-account.sql"
OWNERS = """
    SELECT accounts.email FROM workspaces JOIN accounts ON accounts.id = personal_account_id
    ORDER BY email
"""


def _dsn(url: URL) -> str:
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


def test_migrations_match_the_models(owner_url: URL) -> None:
    command.check(alembic_config(owner_url))


@pytest.mark.parametrize("emails", [[], ["person-1@example.com", "person-2@example.com"]])
def test_existing_accounts_get_a_personal_workspace(emails: list[str]) -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "9ac8183e2580")
        with psycopg.connect(_dsn(url)) as connection:
            for email in emails:
                connection.execute(
                    "INSERT INTO accounts (name, email) VALUES ('Invented Person', %s)", [email]
                )

        command.upgrade(alembic_config(url), "head")

        with psycopg.connect(_dsn(url)) as connection:
            owners = [email for (email,) in connection.execute(OWNERS)]
            events = connection.execute(
                "SELECT actor_id, action, jsonb_array_length(changes) FROM events"
            ).fetchall()
    assert owners == emails
    assert events == ([(None, "workspace.created", len(emails))] if emails else [])


def test_local_account_has_a_personal_workspace_and_can_be_added_twice() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "head")
        with psycopg.connect(_dsn(url)) as connection:
            for _ in range(2):
                connection.execute(ADD_LOCAL_ACCOUNT.read_bytes())

            owners = connection.execute(OWNERS).fetchall()
            events = connection.execute(
                "SELECT action, jsonb_path_query_array(changes, '$[*].kind') FROM events"
            ).fetchall()
    assert owners == [("person@example.com",)]
    assert events == [("account.created", ["account", "workspace"])]
