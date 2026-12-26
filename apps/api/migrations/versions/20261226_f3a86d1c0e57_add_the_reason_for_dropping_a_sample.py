"""Add the reason for dropping a sample"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3a86d1c0e57"
down_revision: str | None = "11f271f12652"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("samples", sa.Column("drop_reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("samples_drop_reason_check"),
        "samples",
        "char_length(drop_reason) <= 2000 AND drop_reason ~ '[^[:space:]]'",
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM samples WHERE drop_reason IS NOT NULL) THEN
                RAISE EXCEPTION 'There are dropped samples, and they would count again';
            END IF;
        END $$
        """
    )
    op.drop_constraint(op.f("samples_drop_reason_check"), "samples", type_="check")
    op.drop_column("samples", "drop_reason")
