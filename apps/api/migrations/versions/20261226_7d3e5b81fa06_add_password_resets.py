"""Add password resets and their attempts"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d3e5b81fa06"
down_revision: str | None = "c2f0a7d15b94"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "password_reset_attempts",
        sa.Column("email_hash", sa.LargeBinary(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("resets_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("attempts > 0", name=op.f("password_reset_attempts_attempts_check")),
        sa.CheckConstraint(
            "octet_length(email_hash) = 32", name=op.f("password_reset_attempts_email_hash_check")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("password_reset_attempts_pkey")),
        sa.UniqueConstraint("email_hash", name=op.f("password_reset_attempts_email_hash_key")),
    )
    op.create_table(
        "password_resets",
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("code_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(email) <= 254 AND email ~ '^[!-?A-~]+@[!-?A-~]+$'",
            name=op.f("password_resets_email_check"),
        ),
        sa.CheckConstraint(
            "starts_with(code_hash, '$argon2id$')", name=op.f("password_resets_code_hash_check")
        ),
        sa.CheckConstraint("code_attempts >= 0", name=op.f("password_resets_code_attempts_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("password_resets_pkey")),
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON password_reset_attempts, password_resets"
        " TO sample_hub_api"
    )


def downgrade() -> None:
    op.drop_table("password_resets")
    op.drop_table("password_reset_attempts")
