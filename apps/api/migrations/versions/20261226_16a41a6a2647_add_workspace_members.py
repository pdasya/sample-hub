"""Add workspace members"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "16a41a6a2647"
down_revision: str | None = "70b04fe20bb3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workspace_members",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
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
            "role IN ('owner', 'editor', 'viewer')", name=op.f("workspace_members_role_check")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("workspace_members_account_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("workspace_members_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("workspace_members_pkey")),
        sa.UniqueConstraint(
            "workspace_id", "account_id", name=op.f("workspace_members_workspace_id_account_id_key")
        ),
    )
    op.create_index(
        op.f("workspace_members_account_id_idx"), "workspace_members", ["account_id"], unique=False
    )
    # A member keeps their account and workspace: only the role can change.
    op.execute("GRANT SELECT, INSERT, DELETE ON workspace_members TO sample_hub_api")
    op.execute("GRANT UPDATE (role, version, updated_at) ON workspace_members TO sample_hub_api")


def downgrade() -> None:
    op.drop_index(op.f("workspace_members_account_id_idx"), table_name="workspace_members")
    op.drop_table("workspace_members")
