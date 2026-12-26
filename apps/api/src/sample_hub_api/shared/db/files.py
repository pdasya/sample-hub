"""Uploaded files and the measurements they belong to.

Three things are kept apart: a file is what an instrument wrote, a measurement is what was measured,
and a result, which has no table yet, is what a module calculates.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin

FILE_NAME_MAX_LENGTH = 255


class File(Base):
    """An original file. The API can neither change nor delete a row: a correction is another file.

    The content is in the file store, and the row is added once it is there completely.
    """

    __tablename__ = "files"
    __table_args__ = (
        # The same content is one file, also under another name or uploaded twice at once.
        UniqueConstraint("workspace_id", "sha256"),
        # For the foreign key of the links, which keeps a file in its workspace.
        UniqueConstraint("id", "workspace_id"),
        # Kept as the person had it, so spaces around it are allowed.
        CheckConstraint(
            f"char_length(name) BETWEEN 1 AND {FILE_NAME_MAX_LENGTH}"
            " AND name ~ '[^[:space:]]' AND name !~ '[/[:cntrl:]]'"
            " AND name NOT IN ('.', '..')",
            name="name",
        ),
        CheckConstraint("size_bytes > 0", name="size_bytes"),
        CheckConstraint("octet_length(sha256) = 32", name="sha256"),
        Index(None, "uploaded_by_id"),
    )

    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    # Without folders. The name of the first upload, if the same content came under several.
    name: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    # Of the content as it was uploaded.
    sha256: Mapped[bytes]
    uploaded_by_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Measurement(TimestampMixin, Base):
    """What was measured in one attempt. It can exist before its file.

    It has no version. Whoever changes it or its files raises the version of the attempt, so that
    nobody confirms an attempt whose files have just changed.
    """

    __tablename__ = "measurements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["attempt_id", "series_id"], ["attempts.id", "attempts.series_id"], ondelete="RESTRICT"
        ),
        # For the foreign key of the links.
        UniqueConstraint("id", "workspace_id"),
        CheckConstraint(NAME_CHECK, name="name"),
        Index(None, "series_id", "workspace_id"),
    )

    # The one of the series, repeated here so that the files can be compared with it.
    workspace_id: Mapped[UUID]
    # The one of the attempt.
    series_id: Mapped[UUID]
    attempt_id: Mapped[UUID]
    # Tells several measurements of one attempt apart, such as diffusivity and heat capacity.
    name: Mapped[str | None]


# Also at most one without a name, so that two people who add the first file share a measurement.
Index(
    "measurements_name_key",
    Measurement.attempt_id,
    func.lower(Measurement.name),
    unique=True,
    postgresql_nulls_not_distinct=True,
)


class MeasurementFile(Base):
    """One file of one measurement. A file with several crystals has a row for each of them."""

    __tablename__ = "measurement_files"
    __table_args__ = (
        ForeignKeyConstraint(
            ["measurement_id", "workspace_id"],
            ["measurements.id", "measurements.workspace_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["file_id", "workspace_id"], ["files.id", "files.workspace_id"], ondelete="RESTRICT"
        ),
        UniqueConstraint("measurement_id", "file_id"),
        Index(None, "file_id"),
    )

    # The one of both, so that a file never becomes visible in another workspace.
    workspace_id: Mapped[UUID]
    measurement_id: Mapped[UUID]
    file_id: Mapped[UUID]
