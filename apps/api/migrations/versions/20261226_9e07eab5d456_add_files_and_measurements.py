"""Add files and measurements"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9e07eab5d456"
down_revision: str | None = "11f271f12652"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "files",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 255"
            " AND name ~ '[^[:space:]]' AND name !~ '[/[:cntrl:]]'"
            " AND name NOT IN ('.', '..')",
            name=op.f("files_name_check"),
        ),
        sa.CheckConstraint("octet_length(sha256) = 32", name=op.f("files_sha256_check")),
        sa.CheckConstraint("size_bytes > 0", name=op.f("files_size_bytes_check")),
        sa.ForeignKeyConstraint(
            ["uploaded_by_id"],
            ["accounts.id"],
            name=op.f("files_uploaded_by_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("files_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("files_pkey")),
        sa.UniqueConstraint("id", "workspace_id", name=op.f("files_id_workspace_id_key")),
        sa.UniqueConstraint("workspace_id", "sha256", name=op.f("files_workspace_id_sha256_key")),
    )
    op.create_index(op.f("files_uploaded_by_id_idx"), "files", ["uploaded_by_id"], unique=False)
    op.create_unique_constraint(op.f("attempts_id_series_id_key"), "attempts", ["id", "series_id"])
    op.create_table(
        "measurements",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 200"
            " AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
            name=op.f("measurements_name_check"),
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id", "series_id"],
            ["attempts.id", "attempts.series_id"],
            name=op.f("measurements_attempt_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            name=op.f("measurements_series_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("measurements_pkey")),
        sa.UniqueConstraint("id", "workspace_id", name=op.f("measurements_id_workspace_id_key")),
    )
    op.create_index(
        "measurements_name_key",
        "measurements",
        ["attempt_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        op.f("measurements_series_id_workspace_id_idx"),
        "measurements",
        ["series_id", "workspace_id"],
        unique=False,
    )
    op.create_table(
        "measurement_files",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("measurement_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["file_id", "workspace_id"],
            ["files.id", "files.workspace_id"],
            name=op.f("measurement_files_file_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["measurement_id", "workspace_id"],
            ["measurements.id", "measurements.workspace_id"],
            name=op.f("measurement_files_measurement_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("measurement_files_pkey")),
        sa.UniqueConstraint(
            "measurement_id", "file_id", name=op.f("measurement_files_measurement_id_file_id_key")
        ),
    )
    op.create_index(
        op.f("measurement_files_file_id_idx"), "measurement_files", ["file_id"], unique=False
    )
    # An original file never changes, and the API cannot say when it was uploaded.
    op.execute("GRANT SELECT ON files TO sample_hub_api")
    op.execute(
        "GRANT INSERT (id, workspace_id, name, size_bytes, sha256, uploaded_by_id)"
        " ON files TO sample_hub_api"
    )
    # A measurement stays with its attempt. Only the link to a file can be removed.
    op.execute("GRANT SELECT, INSERT ON measurements TO sample_hub_api")
    op.execute("GRANT UPDATE (name, updated_at) ON measurements TO sample_hub_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON measurement_files TO sample_hub_api")


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM files) OR EXISTS (SELECT FROM measurements) THEN
                RAISE EXCEPTION 'There are files or measurements, and they would be lost';
            END IF;
        END $$
        """
    )
    op.drop_index(op.f("measurement_files_file_id_idx"), table_name="measurement_files")
    op.drop_table("measurement_files")
    op.drop_index(op.f("measurements_series_id_workspace_id_idx"), table_name="measurements")
    op.drop_index(
        "measurements_name_key", table_name="measurements", postgresql_nulls_not_distinct=True
    )
    op.drop_table("measurements")
    op.drop_constraint(op.f("attempts_id_series_id_key"), "attempts", type_="unique")
    op.drop_index(op.f("files_uploaded_by_id_idx"), table_name="files")
    op.drop_table("files")
