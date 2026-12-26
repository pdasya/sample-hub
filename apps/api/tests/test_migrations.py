from pathlib import Path

import psycopg
import pytest
from alembic import command
from sqlalchemy import URL
from sqlalchemy.exc import DBAPIError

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
            expected = connection.execute(
                "SELECT id::text, personal_account_id::text FROM workspaces ORDER BY id"
            ).fetchall()
            events = connection.execute(
                "SELECT actor_id, action, changes FROM events ORDER BY id"
            ).fetchall()
    assert owners == emails
    if not emails:
        assert events == []
        return
    (actor_id, action, changes), (_, copied, templates) = events
    assert (copied, len(templates)) == ("step_template.copied", 2 * len(emails))
    assert (actor_id, action) == (None, "workspace.created")
    assert sorted(changes, key=lambda change: change["id"]) == [
        {"kind": "workspace", "id": id_, "old": None, "new": {"personal_account_id": account_id}}
        for id_, account_id in expected
    ]


def test_local_account_has_a_personal_workspace_and_can_be_added_twice() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "head")
        with psycopg.connect(_dsn(url)) as connection:
            for _ in range(2):
                connection.execute(ADD_LOCAL_ACCOUNT.read_bytes())

            owners = connection.execute(OWNERS).fetchall()
            events = connection.execute(
                "SELECT action, jsonb_path_query_array(changes, '$[*].kind') FROM events"
                " ORDER BY id"
            ).fetchall()
    assert owners == [("person@example.com",)]
    assert events == [
        ("account.created", ["account", "workspace"]),
        ("step_template.copied", ["step_template", "step_template"]),
    ]


def _add_parameters(connection: psycopg.Connection, units: list[str | None]) -> None:
    """One sample with the value 600 for a parameter in each unit."""
    connection.execute(
        """
        WITH account AS (
            INSERT INTO accounts (name, email) VALUES ('Invented Person', 'person@example.com')
            RETURNING id
        ), workspace AS (
            INSERT INTO workspaces (personal_account_id) SELECT id FROM account RETURNING id
        )
        INSERT INTO series (workspace_id, owner_id, name)
        SELECT workspace.id, account.id, 'Invented' FROM workspace, account
        """
    )
    connection.execute(
        "INSERT INTO samples (workspace_id, series_id, label)"
        " SELECT workspace_id, id, 'INVENTED-01' FROM series"
    )
    for number, unit in enumerate(units):
        connection.execute(
            "INSERT INTO series_parameters (series_id, name, unit) SELECT id, %s, %s FROM series",
            [f"parameter {number}", unit],
        )
    connection.execute(
        "INSERT INTO sample_parameter_values (sample_id, parameter_id, series_id, value)"
        " SELECT samples.id, series_parameters.id, series_id, 600"
        " FROM samples JOIN series_parameters USING (series_id)"
    )


def test_units_typed_as_text_become_units_of_a_quantity_and_back() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "22a9b30c46a7")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [None, "°C", "\u03bcV/K"])

        command.upgrade(alembic_config(url), "c6d15f0b83ae")

        with psycopg.connect(_dsn(url)) as connection:
            values = connection.execute(
                "SELECT quantities.code, units.symbol, value, value_si"
                " FROM sample_parameter_values"
                " JOIN series_parameters ON series_parameters.id = parameter_id"
                " JOIN units ON units.id = unit_id"
                " JOIN quantities ON quantities.id = quantity_id"
                " ORDER BY series_parameters.name"
            ).fetchall()
        assert values == [
            ("number", "1", 600, 600.0),
            ("temperature", "°C", 600, 873.15),
            ("seebeck_coefficient", "\u00b5V/K", 600, 6e-4),
        ]

        command.downgrade(alembic_config(url), "22a9b30c46a7")

        with psycopg.connect(_dsn(url)) as connection:
            units = connection.execute("SELECT unit FROM series_parameters ORDER BY name")
            assert units.fetchall() == [(None,), ("°C",), ("\u00b5V/K",)]


def test_downgrade_does_not_lose_the_quantity_of_a_parameter() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "22a9b30c46a7")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, ["Å"])
        command.upgrade(alembic_config(url), "c6d15f0b83ae")
        with psycopg.connect(_dsn(url)) as connection:
            connection.execute(
                "UPDATE series_parameters SET unit_id = units.id FROM units WHERE symbol = 'nm'"
            )

        with pytest.raises(DBAPIError, match="which quantity"):
            command.downgrade(alembic_config(url), "22a9b30c46a7")


# nm belongs to two quantities.
@pytest.mark.parametrize("unit", ["invented", "nm"])
def test_unit_that_names_no_single_quantity_stops_the_migration(unit: str) -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "22a9b30c46a7")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [unit])

        with pytest.raises(DBAPIError, match=f"fit no single quantity: {unit}"):
            command.upgrade(alembic_config(url), "c6d15f0b83ae")


def test_steps_are_added_to_a_database_with_pieces_and_not_lost() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "d2e532a6f764")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [])
            connection.execute(
                "INSERT INTO pieces (workspace_id, series_id, sample_id, label, kind)"
                " SELECT workspace_id, series_id, id, 'INVENTED-01-C1', 'crystal' FROM samples"
            )

        command.upgrade(alembic_config(url), "11f271f12652")
        command.downgrade(alembic_config(url), "d2e532a6f764")
        command.upgrade(alembic_config(url), "11f271f12652")

        with psycopg.connect(_dsn(url)) as connection:
            assert connection.execute("SELECT label FROM pieces").fetchall() == [
                ("INVENTED-01-C1",)
            ]
            connection.execute(
                "INSERT INTO series_steps (series_id, step_type_id, name, done_on, position)"
                " SELECT series.id, step_types.id, step_types.name, done_on, 1"
                " FROM series, step_types WHERE code = 'annealing'"
            )

        with pytest.raises(DBAPIError, match="would be lost"):
            command.downgrade(alembic_config(url), "d2e532a6f764")


def test_files_can_be_taken_back_only_while_there_are_none() -> None:
    with new_database() as url:
        for _ in range(2):
            command.upgrade(alembic_config(url), "9e07eab5d456")
            command.downgrade(alembic_config(url), "11f271f12652")
        command.upgrade(alembic_config(url), "9e07eab5d456")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [])
            connection.execute(
                "INSERT INTO files (workspace_id, name, size_bytes, sha256, uploaded_by_id)"
                " SELECT workspace_id, 'invented.dat', 1, sha256('a'), owner_id FROM series"
            )

        with pytest.raises(DBAPIError, match="would be lost"):
            command.downgrade(alembic_config(url), "11f271f12652")


def test_reason_for_dropping_can_be_taken_back_only_while_no_sample_is_dropped() -> None:
    with new_database() as url:
        for _ in range(2):
            command.upgrade(alembic_config(url), "f3a86d1c0e57")
            command.downgrade(alembic_config(url), "9e07eab5d456")
        command.upgrade(alembic_config(url), "f3a86d1c0e57")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [])
            connection.execute(
                "INSERT INTO samples (workspace_id, series_id, label, drop_reason)"
                " SELECT workspace_id, id, 'INVENTED-DROPPED', 'Invented: it broke' FROM series"
            )

        with pytest.raises(DBAPIError, match="would count again"):
            command.downgrade(alembic_config(url), "9e07eab5d456")


CONTENT = """
    SELECT templates.name, is_default, steps.name, steps.step_type_id, steps.done_on,
        steps.position, steps.is_optional, steps.is_extra,
        array_agg(required.name ORDER BY required.position)
    FROM step_templates AS templates
    JOIN template_steps AS steps ON steps.step_template_id = templates.id
    LEFT JOIN template_requirements AS requirements ON requirements.step_id = steps.id
    LEFT JOIN template_steps AS required ON required.id = requirements.required_step_id
    WHERE workspace_id IS NOT DISTINCT FROM %s
    GROUP BY templates.id, steps.id
    ORDER BY templates.id, steps.position
"""


def test_every_workspace_gets_the_ready_templates_and_does_not_lose_its_own() -> None:
    with new_database() as url:
        command.upgrade(alembic_config(url), "aa402ddc0a41")
        with psycopg.connect(_dsn(url)) as connection:
            _add_parameters(connection, [])

        command.upgrade(alembic_config(url), "d4b86f20c9e1")
        command.downgrade(alembic_config(url), "aa402ddc0a41")
        command.upgrade(alembic_config(url), "d4b86f20c9e1")

        with psycopg.connect(_dsn(url)) as connection:
            connection.execute("INSERT INTO workspaces (name) VALUES ('Invented Group')")
            ready = connection.execute(CONTENT, [None]).fetchall()
            workspaces = connection.execute("SELECT id FROM workspaces").fetchall()
            copies = [connection.execute(CONTENT, row).fetchall() for row in workspaces]
            assert len(ready) == 19
            assert copies == [ready, ready]
            connection.execute(
                "INSERT INTO events (action, changes, sample_ids)"
                " VALUES ('step_template.changed', '[{}]', '{}')"
            )

        with pytest.raises(DBAPIError, match="would be lost"):
            command.downgrade(alembic_config(url), "aa402ddc0a41")
