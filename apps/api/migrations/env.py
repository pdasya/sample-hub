"""Alembic runs this file for every command that needs the database."""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from sample_hub_api.shared.db.tables import Base

config = context.config

# Only on the command line: tests call Alembic from Python and keep their own logging.
if config.cmd_opts is not None and config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations() -> None:
    # Not the settings of the API: a migration needs no file store, and it signs in as the role that
    # owns the tables, whose password the API never gets.
    url = (
        config.get_main_option("sqlalchemy.url") or os.environ["SAMPLE_HUB_MIGRATION_DATABASE_URL"]
    )
    with create_engine(url, poolclass=NullPool, hide_parameters=True).connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Migrations run only on a database. `--sql` is not supported.")

run_migrations()
