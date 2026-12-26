"""Add series and samples"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "22a9b30c46a7"
down_revision: str | None = "b81d4f6a2c97"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _one_line(column: str, max_length: int) -> str:
    return (
        f"char_length({column}) BETWEEN 1 AND {max_length}"
        f" AND {column} !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
    )


def upgrade() -> None:
    op.create_table(
        "series",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("formula", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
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
            _one_line("formula", 200),
            name=op.f("series_formula_check"),
        ),
        sa.CheckConstraint(
            _one_line("name", 200),
            name=op.f("series_name_check"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["accounts.id"], name=op.f("series_owner_id_fkey"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("series_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("series_pkey")),
        sa.UniqueConstraint("id", "workspace_id", name=op.f("series_id_workspace_id_key")),
    )
    op.create_index(op.f("series_owner_id_idx"), "series", ["owner_id"])
    op.create_index(op.f("series_workspace_id_idx"), "series", ["workspace_id"])
    op.create_table(
        "samples",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("composition", sa.Text(), nullable=True),
        sa.Column("storage_place", sa.Text(), nullable=True),
        sa.Column("responsible_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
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
            _one_line("composition", 200),
            name=op.f("samples_composition_check"),
        ),
        sa.CheckConstraint(
            _one_line("label", 100),
            name=op.f("samples_label_check"),
        ),
        sa.CheckConstraint(
            r"label IS NFC NORMALIZED"
            r" AND label !~ '[\u00A0\u00AD\u2000-\u206F\u2212\u3000\uFEFF]'",
            name=op.f("samples_label_characters_check"),
        ),
        sa.CheckConstraint(
            _one_line("storage_place", 200),
            name=op.f("samples_storage_place_check"),
        ),
        sa.ForeignKeyConstraint(
            ["responsible_id"],
            ["accounts.id"],
            name=op.f("samples_responsible_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            name=op.f("samples_series_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("samples_pkey")),
        sa.UniqueConstraint("id", "series_id", name=op.f("samples_id_series_id_key")),
    )
    op.create_index(
        "samples_label_key",
        "samples",
        ["workspace_id", sa.literal_column("lower(label)")],
        unique=True,
    )
    op.create_index(op.f("samples_responsible_id_idx"), "samples", ["responsible_id"])
    op.create_index(
        op.f("samples_series_id_workspace_id_idx"),
        "samples",
        ["series_id", "workspace_id"],
        unique=False,
    )
    op.create_table(
        "series_parameters",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("unit", sa.Text(), nullable=True),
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
            _one_line("name", 200),
            name=op.f("series_parameters_name_check"),
        ),
        sa.CheckConstraint(
            _one_line("unit", 40),
            name=op.f("series_parameters_unit_check"),
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["series.id"],
            name=op.f("series_parameters_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("series_parameters_pkey")),
        sa.UniqueConstraint("id", "series_id", name=op.f("series_parameters_id_series_id_key")),
        sa.UniqueConstraint("series_id", "name", name=op.f("series_parameters_series_id_name_key")),
    )
    op.create_table(
        "sample_parameter_values",
        sa.Column("sample_id", sa.Uuid(), nullable=False),
        sa.Column("parameter_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("value", sa.Numeric(), nullable=False),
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
            "value NOT IN ('NaN', 'Infinity', '-Infinity')",
            name=op.f("sample_parameter_values_value_check"),
        ),
        sa.ForeignKeyConstraint(
            ["parameter_id", "series_id"],
            ["series_parameters.id", "series_parameters.series_id"],
            name=op.f("sample_parameter_values_parameter_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sample_id", "series_id"],
            ["samples.id", "samples.series_id"],
            name=op.f("sample_parameter_values_sample_id_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("sample_parameter_values_pkey")),
        sa.UniqueConstraint(
            "sample_id",
            "parameter_id",
            name=op.f("sample_parameter_values_sample_id_parameter_id_key"),
        ),
    )
    op.create_index(
        op.f("sample_parameter_values_parameter_id_value_idx"),
        "sample_parameter_values",
        ["parameter_id", "value"],
        unique=False,
    )
    op.create_table(
        "sample_tags",
        sa.Column("sample_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            _one_line("name", 200),
            name=op.f("sample_tags_name_check"),
        ),
        sa.ForeignKeyConstraint(
            ["sample_id"],
            ["samples.id"],
            name=op.f("sample_tags_sample_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("sample_tags_pkey")),
    )
    op.create_index(
        "sample_tags_name_key",
        "sample_tags",
        ["sample_id", sa.literal_column("lower(name)")],
        unique=True,
    )
    # Deleting a series or a sample comes with the trash. The workspace, the series of a sample and
    # the unit of a parameter cannot change: the values were entered in that unit.
    op.execute("GRANT SELECT, INSERT ON series, samples TO sample_hub_api")
    op.execute("GRANT UPDATE (name, formula, version, updated_at) ON series TO sample_hub_api")
    op.execute(
        "GRANT UPDATE (label, composition, storage_place, responsible_id, version, updated_at)"
        " ON samples TO sample_hub_api"
    )
    op.execute(
        "GRANT SELECT, INSERT, DELETE ON series_parameters, sample_parameter_values, sample_tags"
        " TO sample_hub_api"
    )
    op.execute("GRANT UPDATE (name, updated_at) ON series_parameters TO sample_hub_api")
    op.execute("GRANT UPDATE (value, updated_at) ON sample_parameter_values TO sample_hub_api")


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM series) THEN
                RAISE EXCEPTION 'There are series, and they would be lost with their samples';
            END IF;
        END $$
        """
    )
    op.drop_index("sample_tags_name_key", table_name="sample_tags")
    op.drop_table("sample_tags")
    op.drop_index(
        op.f("sample_parameter_values_parameter_id_value_idx"), table_name="sample_parameter_values"
    )
    op.drop_table("sample_parameter_values")
    op.drop_table("series_parameters")
    op.drop_index(op.f("samples_series_id_workspace_id_idx"), table_name="samples")
    op.drop_index(op.f("samples_responsible_id_idx"), table_name="samples")
    op.drop_index("samples_label_key", table_name="samples")
    op.drop_table("samples")
    op.drop_index(op.f("series_workspace_id_idx"), table_name="series")
    op.drop_index(op.f("series_owner_id_idx"), table_name="series")
    op.drop_table("series")
