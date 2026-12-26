"""Add external accounts and sign-ins"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4b7c2d9f135"
down_revision: str | None = "a94f3c08e6d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "external_sign_ins",
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("is_answered", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column(
            "is_email_confirmed", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("code_hash", sa.Text(), nullable=True),
        sa.Column("code_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "char_length(email) <= 254 AND email ~ '^[!-?A-~]+@[!-?A-~]+$'",
            name=op.f("external_sign_ins_email_check"),
        ),
        sa.CheckConstraint(
            "char_length(name) BETWEEN 1 AND 200"
            " AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
            name=op.f("external_sign_ins_name_check"),
        ),
        sa.CheckConstraint("provider IN ('google')", name=op.f("external_sign_ins_provider_check")),
        sa.CheckConstraint(
            "starts_with(code_hash, '$argon2id$')", name=op.f("external_sign_ins_code_hash_check")
        ),
        sa.CheckConstraint(
            "char_length(subject) BETWEEN 1 AND 255", name=op.f("external_sign_ins_subject_check")
        ),
        sa.CheckConstraint(
            "code_attempts >= 0", name=op.f("external_sign_ins_code_attempts_check")
        ),
        sa.CheckConstraint(
            "email IS NOT NULL OR NOT is_email_confirmed",
            name=op.f("external_sign_ins_is_email_confirmed_check"),
        ),
        sa.CheckConstraint(
            "num_nulls(code_hash, code_expires_at) <> 1", name=op.f("external_sign_ins_code_check")
        ),
        sa.CheckConstraint(
            "num_nulls(subject, name, email) = 3"
            " OR (num_nulls(subject, name, email) = 0 AND is_answered)",
            name=op.f("external_sign_ins_identity_check"),
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32", name=op.f("external_sign_ins_token_hash_check")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("external_sign_ins_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("external_sign_ins_token_hash_key")),
    )
    op.create_table(
        "external_accounts",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("provider IN ('google')", name=op.f("external_accounts_provider_check")),
        sa.CheckConstraint(
            "char_length(subject) BETWEEN 1 AND 255", name=op.f("external_accounts_subject_check")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("external_accounts_account_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("external_accounts_pkey")),
        sa.UniqueConstraint(
            "provider", "subject", name=op.f("external_accounts_provider_subject_key")
        ),
    )
    op.create_index(
        op.f("external_accounts_account_id_idx"), "external_accounts", ["account_id"], unique=False
    )
    # Nothing removes or changes a linked account yet, so the API may not either.
    op.execute("GRANT SELECT, INSERT ON external_accounts TO sample_hub_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON external_sign_ins TO sample_hub_api")


def downgrade() -> None:
    op.drop_index(op.f("external_accounts_account_id_idx"), table_name="external_accounts")
    op.drop_table("external_accounts")
    op.drop_table("external_sign_ins")
