"""Add sign-in attempts"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ad89df0f1bd9"
down_revision: str | None = "6dd64a37c298"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sign_in_attempts",
        sa.Column("email_hash", sa.LargeBinary(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("resets_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("attempts > 0", name=op.f("sign_in_attempts_attempts_check")),
        sa.CheckConstraint(
            "octet_length(email_hash) = 32", name=op.f("sign_in_attempts_email_hash_check")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("sign_in_attempts_pkey")),
        sa.UniqueConstraint("email_hash", name=op.f("sign_in_attempts_email_hash_key")),
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON sign_in_attempts TO sample_hub_api")


def downgrade() -> None:
    op.drop_table("sign_in_attempts")
