"""Add sign-in with ORCID"""

from collections.abc import Sequence

from alembic import op

revision: str = "b8d15f3a7c42"
down_revision: str | None = "e4b7c2d9f135"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    _replace_check("external_accounts", "provider", "provider IN ('google', 'orcid')")
    _replace_check("external_sign_ins", "provider", "provider IN ('google', 'orcid')")
    _replace_check(
        "external_sign_ins",
        "identity",
        "num_nulls(subject, name, email) = 3 OR (is_answered AND subject IS NOT NULL"
        " AND (name IS NOT NULL OR email IS NULL))",
    )
    _replace_check(
        "external_sign_ins",
        "code",
        "num_nulls(code_hash, code_expires_at) <> 1 AND (email IS NOT NULL OR code_hash IS NULL)",
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM external_accounts WHERE provider = 'orcid') THEN
                RAISE EXCEPTION 'There are accounts that sign in with ORCID';
            END IF;
        END $$
        """
    )
    # Only sign-ins that are under way. The person starts again.
    op.execute("DELETE FROM external_sign_ins WHERE provider = 'orcid'")
    _replace_check("external_sign_ins", "code", "num_nulls(code_hash, code_expires_at) <> 1")
    _replace_check(
        "external_sign_ins",
        "identity",
        "num_nulls(subject, name, email) = 3"
        " OR (num_nulls(subject, name, email) = 0 AND is_answered)",
    )
    _replace_check("external_sign_ins", "provider", "provider IN ('google')")
    _replace_check("external_accounts", "provider", "provider IN ('google')")


def _replace_check(table: str, name: str, condition: str) -> None:
    constraint = op.f(f"{table}_{name}_check")
    op.drop_constraint(constraint, table, type_="check")
    op.create_check_constraint(constraint, table, condition)
