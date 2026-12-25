from alembic import command
from sqlalchemy import URL

from tests.conftest import alembic_config


def test_migrations_match_the_models(owner_url: URL) -> None:
    command.check(alembic_config(owner_url))
