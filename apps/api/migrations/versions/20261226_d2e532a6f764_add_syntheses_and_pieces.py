"""Add syntheses and pieces"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2e532a6f764"
down_revision: str | None = "22a9b30c46a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LABEL_CHECK = (
    "char_length(label) BETWEEN 1 AND 100 AND label !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
)
LABEL_CHARACTERS_CHECK = (
    r"label IS NFC NORMALIZED AND label !~ '[\u00A0\u00AD\u2000-\u206F\u2212\u3000\uFEFF]'"
)


def upgrade() -> None:
    op.create_table(
        "syntheses",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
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
            LABEL_CHECK,
            name=op.f("syntheses_label_check"),
        ),
        sa.CheckConstraint(
            LABEL_CHARACTERS_CHECK,
            name=op.f("syntheses_label_characters_check"),
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            name=op.f("syntheses_series_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("syntheses_pkey")),
        sa.UniqueConstraint("id", "series_id", name=op.f("syntheses_id_series_id_key")),
    )
    op.create_index(
        "syntheses_label_key",
        "syntheses",
        ["workspace_id", sa.literal_column("lower(label)")],
        unique=True,
    )
    op.create_index(
        op.f("syntheses_series_id_workspace_id_idx"),
        "syntheses",
        ["series_id", "workspace_id"],
        unique=False,
    )
    op.create_table(
        "pieces",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("sample_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("cut_from_id", sa.Uuid(), nullable=True),
        sa.Column(
            "cut_from_kind",
            sa.Text(),
            sa.Computed("'pellet'::text", persisted=True),
            nullable=False,
        ),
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
            "(kind IN ('bar', 'disc')) = (cut_from_id IS NOT NULL)",
            name=op.f("pieces_cut_from_check"),
        ),
        sa.CheckConstraint(
            LABEL_CHECK,
            name=op.f("pieces_label_check"),
        ),
        sa.CheckConstraint(
            "kind IN ('crystal', 'powder', 'pellet', 'bar', 'disc')", name=op.f("pieces_kind_check")
        ),
        sa.CheckConstraint(
            LABEL_CHARACTERS_CHECK,
            name=op.f("pieces_label_characters_check"),
        ),
        sa.ForeignKeyConstraint(
            ["cut_from_id", "series_id", "cut_from_kind"],
            ["pieces.id", "pieces.series_id", "pieces.kind"],
            name=op.f("pieces_cut_from_id_series_id_cut_from_kind_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sample_id", "series_id"],
            ["samples.id", "samples.series_id"],
            name=op.f("pieces_sample_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            name=op.f("pieces_series_id_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pieces_pkey")),
        sa.UniqueConstraint("id", "series_id", "kind", name=op.f("pieces_id_series_id_kind_key")),
    )
    op.create_index(op.f("pieces_cut_from_id_idx"), "pieces", ["cut_from_id"], unique=False)
    op.create_index(
        "pieces_label_key",
        "pieces",
        ["workspace_id", sa.literal_column("lower(label)")],
        unique=True,
    )
    op.create_index(
        op.f("pieces_sample_id_series_id_idx"), "pieces", ["sample_id", "series_id"], unique=False
    )
    op.create_index(
        op.f("pieces_series_id_workspace_id_idx"),
        "pieces",
        ["series_id", "workspace_id"],
        unique=False,
    )
    op.add_column("samples", sa.Column("synthesis_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("samples_synthesis_id_series_id_idx"),
        "samples",
        ["synthesis_id", "series_id"],
        unique=False,
    )
    op.create_foreign_key(
        op.f("samples_synthesis_id_series_id_fkey"),
        "samples",
        "syntheses",
        ["synthesis_id", "series_id"],
        ["id", "series_id"],
        ondelete="RESTRICT",
    )
    # Deleting comes with the trash. The API cannot move a piece or a synthesis to another series,
    # whose steps are different ones.
    op.execute("GRANT SELECT, INSERT ON syntheses, pieces TO sample_hub_api")
    op.execute("GRANT UPDATE (label, version, updated_at) ON syntheses TO sample_hub_api")
    op.execute(
        "GRANT UPDATE (sample_id, label, kind, cut_from_id, version, updated_at)"
        " ON pieces TO sample_hub_api"
    )
    op.execute("GRANT UPDATE (synthesis_id) ON samples TO sample_hub_api")


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM syntheses) OR EXISTS (SELECT FROM pieces) THEN
                RAISE EXCEPTION 'There are syntheses or pieces, and they would be lost';
            END IF;
        END $$
        """
    )
    op.drop_constraint(op.f("samples_synthesis_id_series_id_fkey"), "samples", type_="foreignkey")
    op.drop_index(op.f("samples_synthesis_id_series_id_idx"), table_name="samples")
    op.drop_column("samples", "synthesis_id")
    op.drop_index(op.f("pieces_series_id_workspace_id_idx"), table_name="pieces")
    op.drop_index(op.f("pieces_sample_id_series_id_idx"), table_name="pieces")
    op.drop_index("pieces_label_key", table_name="pieces")
    op.drop_index(op.f("pieces_cut_from_id_idx"), table_name="pieces")
    op.drop_table("pieces")
    op.drop_index(op.f("syntheses_series_id_workspace_id_idx"), table_name="syntheses")
    op.drop_index("syntheses_label_key", table_name="syntheses")
    op.drop_table("syntheses")
