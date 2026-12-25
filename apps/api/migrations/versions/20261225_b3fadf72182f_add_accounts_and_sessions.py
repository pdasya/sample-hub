"""Add accounts and sessions"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3fadf72182f"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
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
            "char_length(email) <= 254 AND email ~ '^[!-?A-~]+@[!-?A-~]+$'",
            name=op.f("accounts_email_check"),
        ),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 200"
            " AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
            name=op.f("accounts_name_check"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("accounts_pkey")),
    )
    op.create_index(
        "accounts_email_key", "accounts", [sa.literal_column("lower(email)")], unique=True
    )
    op.create_table(
        "account_passwords",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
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
            "starts_with(password_hash, '$argon2id$')",
            name=op.f("account_passwords_password_hash_check"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("account_passwords_account_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("account_passwords_pkey")),
        sa.UniqueConstraint("account_id", name=op.f("account_passwords_account_id_key")),
    )
    op.create_table(
        "account_sessions",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "expires_at > created_at", name=op.f("account_sessions_expires_at_check")
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32", name=op.f("account_sessions_token_hash_check")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("account_sessions_account_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("account_sessions_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("account_sessions_token_hash_key")),
    )
    op.create_index(
        op.f("account_sessions_account_id_idx"), "account_sessions", ["account_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("account_sessions_account_id_idx"), table_name="account_sessions")
    op.drop_table("account_sessions")
    op.drop_table("account_passwords")
    op.drop_index("accounts_email_key", table_name="accounts")
    op.drop_table("accounts")
