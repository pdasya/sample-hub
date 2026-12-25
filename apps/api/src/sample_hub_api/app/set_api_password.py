"""Lets the API sign in to the database: `python -m sample_hub_api.app.set_api_password`.

The migrations create the role of the API without a password. This gives it the one from
SAMPLE_HUB_DATABASE_URL, signed in as the role of SAMPLE_HUB_MIGRATION_DATABASE_URL. Run it again to
set a new password.
"""

import os

import psycopg
from psycopg import sql
from sqlalchemy import make_url

API_ROLE = "sample_hub_api"


def set_api_password(api_url: str, migration_url: str) -> None:
    api = make_url(api_url)
    if api.username != API_ROLE or not api.password:
        raise SystemExit(f"SAMPLE_HUB_DATABASE_URL must name the role {API_ROLE} and its password")
    dsn = make_url(migration_url).set(drivername="postgresql")
    with psycopg.connect(dsn.render_as_string(hide_password=False)) as connection:
        # Hashed here, because the server may write the statement to its log.
        password_hash = connection.pgconn.encrypt_password(
            api.password.encode(), API_ROLE.encode(), b"scram-sha-256"
        ).decode()
        connection.execute(
            sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(API_ROLE), sql.Literal(password_hash)
            )
        )


if __name__ == "__main__":
    set_api_password(
        os.environ["SAMPLE_HUB_DATABASE_URL"], os.environ["SAMPLE_HUB_MIGRATION_DATABASE_URL"]
    )
