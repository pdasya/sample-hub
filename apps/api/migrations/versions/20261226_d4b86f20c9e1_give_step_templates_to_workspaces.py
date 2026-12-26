"""Give every workspace step templates of its own"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4b86f20c9e1"
down_revision: str | None = "aa402ddc0a41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Runs with the rights of whoever adds the workspace. The names of templates, and of the steps in
# one template, are unique, so they say which copy belongs to which original.
COPY_TEMPLATES = """
CREATE FUNCTION copy_step_templates(target uuid) RETURNS void LANGUAGE sql
SET search_path = public, pg_temp AS $$
    INSERT INTO step_templates (workspace_id, name, is_default)
    SELECT target, name, is_default FROM step_templates WHERE workspace_id IS NULL ORDER BY id;

    INSERT INTO template_steps
        (step_template_id, step_type_id, name, done_on, position, is_optional, is_extra)
    SELECT copies.id, steps.step_type_id, steps.name, steps.done_on, steps.position,
        steps.is_optional, steps.is_extra
    FROM step_templates AS originals
    JOIN step_templates AS copies ON copies.workspace_id = target AND copies.name = originals.name
    JOIN template_steps AS steps ON steps.step_template_id = originals.id
    WHERE originals.workspace_id IS NULL
    ORDER BY copies.id, steps.position, steps.id;

    INSERT INTO template_requirements (step_template_id, step_id, required_step_id)
    SELECT copies.id, step_copies.id, required_copies.id
    FROM step_templates AS originals
    JOIN step_templates AS copies ON copies.workspace_id = target AND copies.name = originals.name
    JOIN template_requirements AS requirements ON requirements.step_template_id = originals.id
    JOIN template_steps AS steps ON steps.id = requirements.step_id
    JOIN template_steps AS required ON required.id = requirements.required_step_id
    JOIN template_steps AS step_copies
        ON step_copies.step_template_id = copies.id AND step_copies.name = steps.name
    JOIN template_steps AS required_copies
        ON required_copies.step_template_id = copies.id AND required_copies.name = required.name
    WHERE originals.workspace_id IS NULL
    ORDER BY requirements.id;
$$
"""


def upgrade() -> None:
    op.add_column("step_templates", sa.Column("workspace_id", sa.Uuid(), nullable=True))
    op.add_column(
        "step_templates",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )
    for column in ("created_at", "updated_at"):
        op.add_column(
            "step_templates",
            sa.Column(
                column,
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
    op.create_foreign_key(
        op.f("step_templates_workspace_id_fkey"),
        "step_templates",
        "workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.alter_column("step_templates", "code", nullable=True)
    op.create_check_constraint(
        op.f("step_templates_ready_check"),
        "step_templates",
        "(workspace_id IS NULL) = (code IS NOT NULL)",
    )
    op.drop_index("step_templates_default_key", table_name="step_templates")
    op.create_index(
        "step_templates_default_key",
        "step_templates",
        ["workspace_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        "step_templates_name_key",
        "step_templates",
        ["workspace_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    # Without `code`, so the API cannot add a ready template.
    op.execute(
        "GRANT INSERT (workspace_id, name, is_default, version) ON step_templates TO sample_hub_api"
    )
    op.execute(
        "GRANT UPDATE (name, is_default, version, updated_at) ON step_templates TO sample_hub_api"
    )
    op.execute("GRANT DELETE ON step_templates, template_steps TO sample_hub_api")
    op.execute("GRANT INSERT ON template_steps, template_requirements TO sample_hub_api")

    op.execute(COPY_TEMPLATES)
    op.execute(
        """
        CREATE FUNCTION copy_step_templates_to_new_workspace() RETURNS trigger LANGUAGE plpgsql
        SET search_path = public, pg_temp AS $$
        BEGIN
            PERFORM copy_step_templates(NEW.id);
            RETURN NULL;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER copy_step_templates AFTER INSERT ON workspaces"
        " FOR EACH ROW EXECUTE FUNCTION copy_step_templates_to_new_workspace()"
    )
    op.execute("SELECT copy_step_templates(id) FROM workspaces ORDER BY id")
    op.execute(
        """
        INSERT INTO events (action, changes, sample_ids)
        SELECT
            'step_template.copied',
            jsonb_agg(
                jsonb_build_object(
                    'kind', 'step_template',
                    'id', id,
                    'old', NULL,
                    'new', jsonb_build_object(
                        'workspace_id', workspace_id, 'name', name, 'is_default', is_default
                    )
                )
                ORDER BY id
            ),
            '{}'
        FROM step_templates
        WHERE workspace_id IS NOT NULL
        HAVING count(*) > 0
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (
                SELECT FROM events
                WHERE action IN
                    ('step_template.created', 'step_template.changed', 'step_template.deleted')
            ) THEN
                RAISE EXCEPTION 'Step templates that people changed would be lost';
            END IF;
        END $$
        """
    )
    op.execute("DROP TRIGGER copy_step_templates ON workspaces")
    op.execute("DROP FUNCTION copy_step_templates_to_new_workspace()")
    op.execute("DROP FUNCTION copy_step_templates(uuid)")
    op.execute("DELETE FROM step_templates WHERE workspace_id IS NOT NULL")
    op.execute(
        "REVOKE INSERT (workspace_id, name, is_default, version),"
        " UPDATE (name, is_default, version, updated_at) ON step_templates FROM sample_hub_api"
    )
    op.execute("REVOKE DELETE ON step_templates, template_steps FROM sample_hub_api")
    op.execute("REVOKE INSERT ON template_steps, template_requirements FROM sample_hub_api")
    op.drop_index("step_templates_name_key", table_name="step_templates")
    op.drop_index("step_templates_default_key", table_name="step_templates")
    op.drop_constraint(op.f("step_templates_ready_check"), "step_templates", type_="check")
    op.drop_constraint(
        op.f("step_templates_workspace_id_fkey"), "step_templates", type_="foreignkey"
    )
    op.alter_column("step_templates", "code", nullable=False)
    for column in ("updated_at", "created_at", "version", "workspace_id"):
        op.drop_column("step_templates", column)
    op.create_index(
        "step_templates_default_key",
        "step_templates",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
