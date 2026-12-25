"""Add events and the role of the API"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "6dd64a37c298"
down_revision: str | None = "b3fadf72182f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACCOUNT_TABLES = "accounts, account_passwords, account_sessions"

# Roles belong to the whole server, so another database, or another run of the tests at this moment,
# may have created it. It cannot sign in until `sample_hub_api.app.set_api_password` has run.
CREATE_API_ROLE = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sample_hub_api') THEN
        CREATE ROLE sample_hub_api NOLOGIN;
    END IF;
EXCEPTION
    WHEN duplicate_object OR unique_violation THEN NULL;
END
$$
"""

# For a role that somebody else created, for example a hosting provider. Grants do not limit a
# superuser or an owner, and a member of another role can switch to it even without its rights.
CHECK_API_ROLE = """
DO $$
DECLARE
    api CONSTANT oid := 'sample_hub_api'::regrole;
BEGIN
    IF (SELECT rolsuper FROM pg_roles WHERE oid = api)
        OR EXISTS (SELECT FROM pg_auth_members WHERE member = api)
        OR EXISTS (SELECT FROM pg_database WHERE datname = current_database() AND datdba = api)
        OR EXISTS (
            SELECT FROM pg_class JOIN pg_namespace ON pg_namespace.oid = relnamespace
            WHERE pg_class.oid = 'events'::regclass AND api IN (relowner, nspowner)
        )
        OR has_table_privilege(api, 'events', 'DELETE, TRUNCATE, TRIGGER')
        OR has_any_column_privilege(api, 'events', 'UPDATE')
        OR has_column_privilege(api, 'events', 'created_at', 'INSERT')
        OR has_column_privilege(api, 'events', 'id', 'INSERT')
    THEN
        RAISE EXCEPTION 'The role sample_hub_api could change, delete or backdate events'
            USING HINT = 'It must be no superuser, own nothing and be a member of no other role.';
    END IF;
END
$$
"""


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("changes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sample_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("action ~ '^[a-z_]+[.][a-z_]+$'", name=op.f("events_action_check")),
        sa.CheckConstraint(
            "jsonb_typeof(changes) = 'array' AND changes <> '[]'", name=op.f("events_changes_check")
        ),
        sa.CheckConstraint(
            "array_position(sample_ids, NULL) IS NULL", name=op.f("events_sample_ids_check")
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["accounts.id"], name=op.f("events_actor_id_fkey"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("events_pkey")),
    )
    op.create_index(op.f("events_actor_id_idx"), "events", ["actor_id"], unique=False)
    op.create_index(
        op.f("events_sample_ids_idx"),
        "events",
        ["sample_ids"],
        unique=False,
        postgresql_using="gin",
    )
    op.execute(CREATE_API_ROLE)
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {ACCOUNT_TABLES} TO sample_hub_api")
    # Default privileges of the server may already have granted more on a new table.
    op.execute("REVOKE ALL ON events FROM PUBLIC, sample_hub_api")
    # The time and the id are left out, so that the API cannot backdate an event.
    op.execute(
        "GRANT SELECT, INSERT (actor_id, action, changes, sample_ids) ON events TO sample_hub_api"
    )
    op.execute(CHECK_API_ROLE)


def downgrade() -> None:
    # The role stays, because other databases of the server may use it.
    op.execute(f"REVOKE ALL ON {ACCOUNT_TABLES} FROM sample_hub_api")
    op.drop_index(op.f("events_sample_ids_idx"), table_name="events", postgresql_using="gin")
    op.drop_index(op.f("events_actor_id_idx"), table_name="events")
    op.drop_table("events")
