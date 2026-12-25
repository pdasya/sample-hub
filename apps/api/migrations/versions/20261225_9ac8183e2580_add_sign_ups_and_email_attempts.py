"""Add sign-ups and email attempts"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9ac8183e2580"
down_revision: str | None = "ad89df0f1bd9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "email_attempts",
        sa.Column("email_hash", sa.LargeBinary(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("resets_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("attempts > 0", name=op.f("email_attempts_attempts_check")),
        sa.CheckConstraint(
            "octet_length(email_hash) = 32", name=op.f("email_attempts_email_hash_check")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("email_attempts_pkey")),
        sa.UniqueConstraint("email_hash", name=op.f("email_attempts_email_hash_key")),
    )
    op.create_table(
        "sign_ups",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("code_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(email) <= 254 AND email ~ '^[!-?A-~]+@[!-?A-~]+$'",
            name=op.f("sign_ups_email_check"),
        ),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 200"
            " AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
            name=op.f("sign_ups_name_check"),
        ),
        sa.CheckConstraint(
            "starts_with(code_hash, '$argon2id$')", name=op.f("sign_ups_code_hash_check")
        ),
        sa.CheckConstraint(
            "starts_with(password_hash, '$argon2id$')", name=op.f("sign_ups_password_hash_check")
        ),
        sa.CheckConstraint("code_attempts >= 0", name=op.f("sign_ups_code_attempts_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("sign_ups_pkey")),
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON email_attempts, sign_ups TO sample_hub_api")


def downgrade() -> None:
    op.drop_table("sign_ups")
    op.drop_table("email_attempts")
