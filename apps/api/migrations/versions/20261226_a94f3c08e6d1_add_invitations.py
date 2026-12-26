"""Add invitations"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a94f3c08e6d1"
down_revision: str | None = "5e1c94d7a2b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "invitations",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("invited_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("email_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(email) <= 254 AND email ~ '^[!-?A-~]+@[!-?A-~]+$'",
            name=op.f("invitations_email_check"),
        ),
        sa.CheckConstraint(
            "role IN ('owner', 'editor', 'viewer')", name=op.f("invitations_role_check")
        ),
        sa.CheckConstraint(
            "outcome IN ('accepted', 'declined', 'revoked', 'replaced')",
            name=op.f("invitations_outcome_check"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("invitations_expires_at_check")),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("invitations_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invited_by_id"],
            ["accounts.id"],
            name=op.f("invitations_invited_by_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("invitations_pkey")),
    )
    op.create_index(op.f("invitations_workspace_id_idx"), "invitations", ["workspace_id"])
    op.create_index(
        op.f("invitations_invited_by_id_created_at_idx"),
        "invitations",
        ["invited_by_id", "created_at"],
    )
    op.create_index(
        "invitations_open_key",
        "invitations",
        ["workspace_id", sa.literal_column("lower(email)")],
        unique=True,
        postgresql_where=sa.text("outcome IS NULL"),
    )
    # Whom it is for, where and with which role never changes.
    op.execute("GRANT SELECT, INSERT ON invitations TO sample_hub_api")
    op.execute("GRANT UPDATE (outcome, email_sent_at) ON invitations TO sample_hub_api")


def downgrade() -> None:
    op.drop_table("invitations")
