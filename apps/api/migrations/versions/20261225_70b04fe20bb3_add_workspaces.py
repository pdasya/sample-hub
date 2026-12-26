"""Add workspaces"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "70b04fe20bb3"
down_revision: str | None = "9ac8183e2580"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("personal_account_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["personal_account_id"],
            ["accounts.id"],
            name=op.f("workspaces_personal_account_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("workspaces_pkey")),
        sa.UniqueConstraint("personal_account_id", name=op.f("workspaces_personal_account_id_key")),
    )
    # No UPDATE and no DELETE: a personal workspace stays with its account.
    op.execute("GRANT SELECT, INSERT ON workspaces TO sample_hub_api")
    # One event for all, and none if there are no accounts.
    op.execute(
        """
        WITH workspace AS (
            INSERT INTO workspaces (personal_account_id)
            SELECT id FROM accounts ORDER BY id
            RETURNING id, personal_account_id
        )
        INSERT INTO events (action, changes, sample_ids)
        SELECT
            'workspace.created',
            jsonb_agg(jsonb_build_object(
                'kind', 'workspace',
                'id', id,
                'old', NULL,
                'new', jsonb_build_object('personal_account_id', personal_account_id)
            )),
            '{}'
        FROM workspace
        HAVING count(*) > 0
        """
    )


def downgrade() -> None:
    op.drop_table("workspaces")
