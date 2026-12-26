"""Add access to series"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3a9c61e7b24"
down_revision: str | None = "9e07eab5d456"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "series",
        sa.Column("group_access", sa.Text(), server_default="view", nullable=False),
    )
    op.create_check_constraint(
        op.f("series_group_access_check"), "series", "group_access IN ('none', 'view', 'edit')"
    )
    op.execute("GRANT UPDATE (group_access) ON series TO sample_hub_api")
    op.create_table(
        "series_members",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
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
        sa.CheckConstraint("role IN ('editor', 'viewer')", name=op.f("series_members_role_check")),
        sa.ForeignKeyConstraint(
            ["series_id", "workspace_id"],
            ["series.id", "series.workspace_id"],
            name=op.f("series_members_series_id_workspace_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "account_id"],
            ["workspace_members.workspace_id", "workspace_members.account_id"],
            name=op.f("series_members_workspace_id_account_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("series_members_pkey")),
        sa.UniqueConstraint(
            "series_id", "account_id", name=op.f("series_members_series_id_account_id_key")
        ),
    )
    op.create_index(
        op.f("series_members_workspace_id_account_id_idx"),
        "series_members",
        ["workspace_id", "account_id"],
        unique=False,
    )
    # A role stays with its person and series: only the role itself can change.
    op.execute("GRANT SELECT, INSERT, DELETE ON series_members TO sample_hub_api")
    op.execute("GRANT UPDATE (role, updated_at) ON series_members TO sample_hub_api")


def downgrade() -> None:
    # Before this migration every member of a workspace sees every series in it.
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM series WHERE group_access = 'none') THEN
                RAISE EXCEPTION 'Closed series would become visible to the whole workspace';
            END IF;
        END $$
        """
    )
    op.drop_index(op.f("series_members_workspace_id_account_id_idx"), table_name="series_members")
    op.drop_table("series_members")
    op.drop_constraint(op.f("series_group_access_check"), "series", type_="check")
    op.drop_column("series", "group_access")
