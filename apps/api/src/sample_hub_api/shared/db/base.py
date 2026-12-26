"""What all tables have in common."""

from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID

from sqlalchemy import DateTime, Double, MetaData, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# The names PostgreSQL gives by itself, so that plain SQL and SQLAlchemy name a constraint alike.
NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "ck": "%(table_name)s_%(constraint_name)s_check",
}

NAME_MAX_LENGTH = 200


def one_line_check(column: str, max_length: int) -> str:
    """The condition of a CHECK: one line of text, not empty and without spaces around it."""
    return (
        f"char_length({column}) BETWEEN 1 AND {max_length}"
        f" AND {column} !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
    )


# For a column `name`.
NAME_CHECK = one_line_check("name", NAME_MAX_LENGTH)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        datetime: DateTime(timezone=True),
        float: Double(),
        str: Text(),
    }
    # UPDATE returns the values the database sets, so that updated_at can be read after a flush.
    __mapper_args__ = {"eager_defaults": True}

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
