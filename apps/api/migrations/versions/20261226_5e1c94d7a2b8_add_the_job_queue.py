"""Add the job queue"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "5e1c94d7a2b8"
down_revision: str | None = "7d3e5b81fa06"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = Path(__file__).parents[1] / "sql" / "procrastinate_3_12_0.sql"

TABLES = (
    "procrastinate_jobs, procrastinate_events, procrastinate_periodic_defers, procrastinate_workers"
)
# The key of procrastinate_workers is an identity column, which needs no right of its own.
SEQUENCES = (
    "procrastinate_jobs_id_seq, procrastinate_events_id_seq, procrastinate_periodic_defers_id_seq"
)

DROP_FUNCTIONS = """
DO $$
DECLARE
    name text;
BEGIN
    FOR name IN
        SELECT oid::regprocedure FROM pg_proc
        WHERE proname LIKE 'procrastinate\\_%' AND pronamespace = current_schema()::regnamespace
    LOOP
        EXECUTE 'DROP FUNCTION ' || name;
    END LOOP;
END
$$
"""


def upgrade() -> None:
    # Not op.execute(): several statements in one text cannot have parameters, not even none.
    op.get_bind().connection.cursor().execute(SCHEMA.read_text(encoding="utf-8"))
    # The API adds jobs and the worker runs them, both with this role. The functions of the queue
    # run with its rights too.
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLES} TO sample_hub_api")
    op.execute(f"GRANT USAGE ON SEQUENCE {SEQUENCES} TO sample_hub_api")


def downgrade() -> None:
    # CASCADE: a function returns rows of a table, while the triggers need other functions.
    op.execute(f"DROP TABLE {TABLES} CASCADE")
    op.execute(DROP_FUNCTIONS)
    op.execute("DROP TYPE procrastinate_job_to_defer_v2")
    op.execute(
        "DROP TYPE procrastinate_job_status, procrastinate_job_event_type, procrastinate_lock_mode"
    )
