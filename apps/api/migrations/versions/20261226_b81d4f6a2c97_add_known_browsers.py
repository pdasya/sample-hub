"""Add known browsers"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b81d4f6a2c97"
down_revision: str | None = "e4b7c2d9f135"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "known_browsers",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("attempts_reset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "(attempts = 0 AND attempts_reset_at IS NULL)"
            " OR (attempts > 0 AND attempts_reset_at IS NOT NULL)",
            name=op.f("known_browsers_attempts_check"),
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("known_browsers_expires_at_check")),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32", name=op.f("known_browsers_token_hash_check")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("known_browsers_account_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("known_browsers_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("known_browsers_token_hash_key")),
    )
    op.create_index(
        op.f("known_browsers_account_id_idx"), "known_browsers", ["account_id"], unique=False
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON known_browsers TO sample_hub_api")
    # A browser never moves to another account.
    op.execute("GRANT UPDATE (attempts, attempts_reset_at) ON known_browsers TO sample_hub_api")


def downgrade() -> None:
    op.drop_index(op.f("known_browsers_account_id_idx"), table_name="known_browsers")
    op.drop_table("known_browsers")
