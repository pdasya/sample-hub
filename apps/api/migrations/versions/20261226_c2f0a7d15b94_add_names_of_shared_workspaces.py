"""Add names of shared workspaces"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c2f0a7d15b94"
down_revision: str | None = "16a41a6a2647"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("workspaces", sa.Column("name", sa.Text(), nullable=True))
    op.add_column(
        "workspaces",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    op.create_check_constraint(
        op.f("workspaces_name_check"),
        "workspaces",
        "char_length(name) BETWEEN 1 AND 200 AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
    )
    # Fails if there is a shared workspace already. The application could not create one until now.
    op.create_check_constraint(
        op.f("workspaces_shared_name_check"),
        "workspaces",
        "(name IS NULL) = (personal_account_id IS NOT NULL)",
    )
    op.execute("GRANT UPDATE (name, version, updated_at) ON workspaces TO sample_hub_api")


def downgrade() -> None:
    # Without its name, a shared workspace would keep upgrade() from running again.
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM workspaces WHERE personal_account_id IS NULL) THEN
                RAISE EXCEPTION 'There are shared workspaces, and their names would be lost';
            END IF;
        END $$
        """
    )
    op.execute("REVOKE UPDATE (name, version, updated_at) ON workspaces FROM sample_hub_api")
    op.drop_constraint(op.f("workspaces_shared_name_check"), "workspaces")
    op.drop_constraint(op.f("workspaces_name_check"), "workspaces")
    op.drop_column("workspaces", "version")
    op.drop_column("workspaces", "name")
