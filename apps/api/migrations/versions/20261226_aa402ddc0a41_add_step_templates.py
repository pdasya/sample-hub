"""Add step templates"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "aa402ddc0a41"
down_revision: str | None = "f3a9c61e7b24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME_CHECK = (
    "char_length(name) BETWEEN 1 AND 200 AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
)

# The type of each step, what it is done on, and the types that have to be done before it. The
# steps get the names of their types.
type Steps = list[tuple[str, str, list[str]]]

# Code, name, the steps in their order, and the extra ones, which a person can add. The first
# template is the default one.
TEMPLATES: list[tuple[str, str, Steps, Steps]] = [
    (
        "crystals",
        "Crystals",
        [
            ("weighing", "synthesis", []),
            ("synthesis", "synthesis", ["weighing"]),
            ("annealing", "crystal", ["synthesis"]),
            ("seebeck_resistivity", "crystal", ["annealing"]),
        ],
        [
            ("xrd", "synthesis", ["synthesis"]),
            ("sem_edx", "crystal", ["annealing"]),
            ("hall", "crystal", ["annealing"]),
            ("sintering", "pellet", ["synthesis"]),
            ("density", "pellet", ["sintering"]),
            ("thermal", "disc", ["sintering", "density"]),
        ],
    ),
    (
        "sintered_samples",
        "Sintered samples",
        [
            ("weighing", "synthesis", []),
            ("synthesis", "synthesis", ["weighing"]),
            ("sintering", "pellet", ["synthesis"]),
            ("density", "pellet", ["sintering"]),
            ("xrd", "synthesis", ["synthesis"]),
            ("sem_edx", "pellet", ["sintering"]),
            ("seebeck_resistivity", "bar", ["sintering"]),
            ("hall", "bar", ["sintering"]),
            ("thermal", "disc", ["sintering", "density"]),
        ],
        [],
    ),
]


def upgrade() -> None:
    op.create_table(
        "step_templates",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            NAME_CHECK,
            name=op.f("step_templates_name_check"),
        ),
        sa.CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name=op.f("step_templates_code_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("step_templates_pkey")),
        sa.UniqueConstraint("code", name=op.f("step_templates_code_key")),
    )
    op.create_index(
        "step_templates_default_key",
        "step_templates",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.create_table(
        "template_steps",
        sa.Column("step_template_id", sa.Uuid(), nullable=False),
        sa.Column("step_type_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("done_on", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_optional", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_extra", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            NAME_CHECK,
            name=op.f("template_steps_name_check"),
        ),
        sa.CheckConstraint(
            "done_on IN ('synthesis', 'sample', 'crystal', 'powder', 'pellet', 'bar', 'disc')",
            name=op.f("template_steps_done_on_check"),
        ),
        sa.ForeignKeyConstraint(
            ["step_template_id"],
            ["step_templates.id"],
            name=op.f("template_steps_step_template_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["step_type_id"],
            ["step_types.id"],
            name=op.f("template_steps_step_type_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("template_steps_pkey")),
        sa.UniqueConstraint(
            "id", "step_template_id", name=op.f("template_steps_id_step_template_id_key")
        ),
    )
    op.create_index(
        "template_steps_extra_key",
        "template_steps",
        ["step_template_id", "step_type_id"],
        unique=True,
        postgresql_where=sa.text("is_extra"),
    )
    op.create_index(
        "template_steps_name_key",
        "template_steps",
        ["step_template_id", sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_index(
        op.f("template_steps_step_type_id_idx"), "template_steps", ["step_type_id"], unique=False
    )
    op.create_table(
        "template_requirements",
        sa.Column("step_template_id", sa.Uuid(), nullable=False),
        sa.Column("step_id", sa.Uuid(), nullable=False),
        sa.Column("required_step_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "step_id <> required_step_id", name=op.f("template_requirements_not_itself_check")
        ),
        sa.ForeignKeyConstraint(
            ["required_step_id", "step_template_id"],
            ["template_steps.id", "template_steps.step_template_id"],
            name=op.f("template_requirements_required_step_id_step_template_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["step_id", "step_template_id"],
            ["template_steps.id", "template_steps.step_template_id"],
            name=op.f("template_requirements_step_id_step_template_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("template_requirements_pkey")),
        sa.UniqueConstraint(
            "step_id",
            "required_step_id",
            name=op.f("template_requirements_step_id_required_step_id_key"),
        ),
    )
    op.create_index(
        op.f("template_requirements_required_step_id_idx"),
        "template_requirements",
        ["required_step_id"],
        unique=False,
    )
    # Only migrations change templates so far.
    op.execute(
        "GRANT SELECT ON step_templates, template_steps, template_requirements TO sample_hub_api"
    )
    for index, (code, name, steps, extra_steps) in enumerate(TEMPLATES):
        _add_template(code, name, steps, extra_steps, is_default=index == 0)


def _add_template(
    code: str, name: str, steps: Steps, extra_steps: Steps, *, is_default: bool
) -> None:
    connection = op.get_bind()
    template_id = connection.scalar(
        sa.text(
            "INSERT INTO step_templates (code, name, is_default)"
            " VALUES (:code, :name, :is_default) RETURNING id"
        ),
        {"code": code, "name": name, "is_default": is_default},
    )
    step_ids = {}
    for position, (step_type, done_on, _) in enumerate([*steps, *extra_steps]):
        step_ids[step_type] = connection.scalar(
            sa.text(
                "INSERT INTO template_steps"
                " (step_template_id, step_type_id, name, done_on, position, is_extra)"
                " SELECT :template_id, id, name, :done_on, :position, :is_extra"
                " FROM step_types WHERE code = :step_type RETURNING id"
            ),
            {
                "template_id": template_id,
                "done_on": done_on,
                "position": position,
                "is_extra": position >= len(steps),
                "step_type": step_type,
            },
        )
    for step_type, _, required_types in [*steps, *extra_steps]:
        for required_type in required_types:
            connection.execute(
                sa.text(
                    "INSERT INTO template_requirements"
                    " (step_template_id, step_id, required_step_id)"
                    " VALUES (:template_id, :step_id, :required_step_id)"
                ),
                {
                    "template_id": template_id,
                    "step_id": step_ids[step_type],
                    "required_step_id": step_ids[required_type],
                },
            )


def downgrade() -> None:
    op.drop_index(
        op.f("template_requirements_required_step_id_idx"),
        table_name="template_requirements",
    )
    op.drop_table("template_requirements")
    op.drop_index(op.f("template_steps_step_type_id_idx"), table_name="template_steps")
    op.drop_index("template_steps_name_key", table_name="template_steps")
    op.drop_index(
        "template_steps_extra_key",
        table_name="template_steps",
        postgresql_where=sa.text("is_extra"),
    )
    op.drop_table("template_steps")
    op.drop_index(
        "step_templates_default_key",
        table_name="step_templates",
        postgresql_where=sa.text("is_default"),
    )
    op.drop_table("step_templates")
