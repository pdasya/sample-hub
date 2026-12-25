# Models

## Base

This is `shared/db/base.py`. If the two differ, the code is right.

```python
# shared/db/base.py
from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID

from sqlalchemy import DateTime, Double, MetaData, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "ck": "%(table_name)s_%(constraint_name)s_check",
}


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
```

- The names are the ones PostgreSQL gives by itself, so a constraint has the same name whether SQLAlchemy or plain SQL created it. A `CHECK` needs a name from you, the others get theirs from the convention.
- `updated_at` is set by SQLAlchemy on every `UPDATE` it sends, also on `update(Model)`. Plain SQL has to set it itself.
- An append-only table (events, results) has `created_at` only.

## Table

```python
# shared/db/attempts.py
from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.db.base import Base, TimestampMixin

ATTEMPT_STATES = ("todo", "in_progress", "done", "redo")


class Sample(TimestampMixin, Base):
    __tablename__ = "samples"
    __table_args__ = (
        UniqueConstraint("label"),
        CheckConstraint("char_length(label) BETWEEN 1 AND 40", name="label"),
    )

    label: Mapped[str]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    attempts: Mapped[list["Attempt"]] = relationship(
        back_populates="sample", lazy="raise", passive_deletes="all"
    )

    __mapper_args__ = {
        **Base.__mapper_args__,
        "version_id_col": version,
    }


class Attempt(TimestampMixin, Base):
    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint(f"state IN {ATTEMPT_STATES}", name="state"),
        CheckConstraint("NOT (is_main AND state = 'redo')", name="main_not_redo"),
        CheckConstraint("temperature_k > 0", name="temperature_k"),
        # At most one main attempt of a step of a sample.
        Index(
            "attempts_main_key",
            "sample_id",
            "step",
            unique=True,
            postgresql_where=text("is_main"),
        ),
        Index(None, "sample_id", "step"),
    )

    sample_id: Mapped[UUID] = mapped_column(ForeignKey("samples.id", ondelete="RESTRICT"))
    step: Mapped[str]
    state: Mapped[str] = mapped_column(server_default="todo")
    is_main: Mapped[bool] = mapped_column(server_default=text("false"))
    temperature_k: Mapped[float | None]
    confirmed_at: Mapped[datetime | None]

    sample: Mapped[Sample] = relationship(back_populates="attempts", lazy="raise")
```

- `Mapped[str]` is `NOT NULL`, `Mapped[str | None]` is not.
- `passive_deletes="all"` leaves deleting to the database. Without it SQLAlchemy tries to set `sample_id` of the attempts to `NULL` when a sample is deleted.
- A class with its own `__mapper_args__` replaces the one of `Base`, so repeat it with `**Base.__mapper_args__`.
- The list of states exists twice, in Python and in the `CHECK`. Changing it is a migration.
- Every module with models is imported in `shared/db/tables.py`, which `migrations/env.py` imports. A model that is not imported does not exist for Alembic, and autogenerate then proposes to drop its table.
- `step` is a string only to keep the example short. In the application it is a foreign key to the step of the series.
