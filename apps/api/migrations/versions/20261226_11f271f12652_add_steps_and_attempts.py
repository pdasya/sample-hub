"""Add steps and attempts"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "11f271f12652"
down_revision: str | None = "d2e532a6f764"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME_CHECK = (
    "char_length(name) BETWEEN 1 AND 200 AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
)
DONE_ON_CHECK = "done_on IN ('synthesis', 'sample', 'crystal', 'powder', 'pellet', 'bar', 'disc')"

# Code, name, kind, result, unit of a result that is a number, and what it is usually done on.
STEP_TYPES: list[tuple[str, str, str, str, str | None, str]] = [
    ("weighing", "Weighing", "preparation", "masses", None, "synthesis"),
    ("synthesis", "Synthesis", "preparation", "check", None, "synthesis"),
    ("annealing", "Annealing", "preparation", "check", None, "crystal"),
    ("sintering", "SPS / pressing", "preparation", "check", None, "pellet"),
    ("cutting", "Cutting", "preparation", "check", None, "pellet"),
    ("seebeck_resistivity", "S & ρ", "measurement", "file", None, "crystal"),
    ("hall", "Hall", "measurement", "file", None, "crystal"),
    ("xrd", "XRD", "measurement", "file", None, "synthesis"),
    ("sem_edx", "SEM / EDX", "measurement", "file", None, "crystal"),
    ("thermal", "Thermal (D, Cp)", "measurement", "file", None, "disc"),
    ("density", "Density", "measurement", "number", "g/cm³", "pellet"),
]


def upgrade() -> None:
    op.create_table(
        "step_types",
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("code", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("result", sa.Text(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("done_on", sa.Text(), nullable=False),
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
            "(result = 'number') = (unit_id IS NOT NULL)", name=op.f("step_types_unit_check")
        ),
        sa.CheckConstraint(
            NAME_CHECK,
            name=op.f("step_types_name_check"),
        ),
        sa.CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name=op.f("step_types_code_check")),
        sa.CheckConstraint(
            DONE_ON_CHECK,
            name=op.f("step_types_done_on_check"),
        ),
        sa.CheckConstraint(
            "kind IN ('preparation', 'measurement')", name=op.f("step_types_kind_check")
        ),
        sa.CheckConstraint(
            "result IN ('file', 'number', 'masses', 'check')", name=op.f("step_types_result_check")
        ),
        sa.CheckConstraint(
            "(workspace_id IS NULL) = (code IS NOT NULL)", name=op.f("step_types_built_in_check")
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"], ["units.id"], name=op.f("step_types_unit_id_fkey"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("step_types_workspace_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("step_types_pkey")),
        sa.UniqueConstraint("code", name=op.f("step_types_code_key")),
    )
    op.create_index(
        "step_types_name_key",
        "step_types",
        ["workspace_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(op.f("step_types_unit_id_idx"), "step_types", ["unit_id"], unique=False)
    op.create_table(
        "series_steps",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("step_type_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("done_on", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_optional", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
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
            NAME_CHECK,
            name=op.f("series_steps_name_check"),
        ),
        sa.CheckConstraint(
            DONE_ON_CHECK,
            name=op.f("series_steps_done_on_check"),
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["series.id"],
            name=op.f("series_steps_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["step_type_id"],
            ["step_types.id"],
            name=op.f("series_steps_step_type_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("series_steps_pkey")),
        sa.UniqueConstraint(
            "id", "series_id", "done_on", name=op.f("series_steps_id_series_id_done_on_key")
        ),
        sa.UniqueConstraint("id", "series_id", name=op.f("series_steps_id_series_id_key")),
    )
    op.create_index(
        "series_steps_name_key",
        "series_steps",
        ["series_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_where=sa.text("NOT is_hidden"),
    )
    op.create_index(op.f("series_steps_series_id_idx"), "series_steps", ["series_id"], unique=False)
    op.create_index(
        op.f("series_steps_step_type_id_idx"), "series_steps", ["step_type_id"], unique=False
    )
    op.create_table(
        "step_requirements",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("step_id", sa.Uuid(), nullable=False),
        sa.Column("required_step_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "step_id <> required_step_id", name=op.f("step_requirements_not_itself_check")
        ),
        sa.ForeignKeyConstraint(
            ["required_step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            name=op.f("step_requirements_required_step_id_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            name=op.f("step_requirements_step_id_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("step_requirements_pkey")),
        sa.UniqueConstraint(
            "step_id",
            "required_step_id",
            name=op.f("step_requirements_step_id_required_step_id_key"),
        ),
    )
    op.create_index(
        op.f("step_requirements_required_step_id_idx"),
        "step_requirements",
        ["required_step_id"],
        unique=False,
    )
    op.create_table(
        "skipped_steps",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("sample_id", sa.Uuid(), nullable=False),
        sa.Column("series_step_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["sample_id", "series_id"],
            ["samples.id", "samples.series_id"],
            name=op.f("skipped_steps_sample_id_series_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["series_step_id", "series_id"],
            ["series_steps.id", "series_steps.series_id"],
            name=op.f("skipped_steps_series_step_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("skipped_steps_pkey")),
        sa.UniqueConstraint(
            "sample_id", "series_step_id", name=op.f("skipped_steps_sample_id_series_step_id_key")
        ),
    )
    op.create_index(
        op.f("skipped_steps_series_step_id_idx"), "skipped_steps", ["series_step_id"], unique=False
    )
    op.create_unique_constraint(
        op.f("pieces_id_sample_id_kind_key"), "pieces", ["id", "sample_id", "kind"]
    )
    op.create_table(
        "attempts",
        sa.Column("series_id", sa.Uuid(), nullable=False),
        sa.Column("series_step_id", sa.Uuid(), nullable=False),
        sa.Column("done_on", sa.Text(), nullable=False),
        sa.Column("synthesis_id", sa.Uuid(), nullable=True),
        sa.Column("sample_id", sa.Uuid(), nullable=True),
        sa.Column("piece_id", sa.Uuid(), nullable=True),
        sa.Column("state", sa.Text(), server_default="in_progress", nullable=False),
        sa.Column("redo_reason", sa.Text(), nullable=True),
        sa.Column("is_main", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_in_history", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("performed_by_id", sa.Uuid(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_id", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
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
            "(done_on = 'synthesis') = (synthesis_id IS NOT NULL)"
            " AND (done_on = 'synthesis') = (sample_id IS NULL)"
            " AND (done_on IN ('synthesis', 'sample')) = (piece_id IS NULL)",
            name=op.f("attempts_done_on_check"),
        ),
        sa.CheckConstraint(
            "(confirmed_at IS NULL) = (confirmed_by_id IS NULL)"
            " AND (state <> 'done' OR confirmed_at IS NOT NULL)"
            " AND (state <> 'in_progress' OR confirmed_at IS NULL)",
            name=op.f("attempts_confirmed_check"),
        ),
        sa.CheckConstraint(
            "(state = 'redo') = (redo_reason IS NOT NULL)", name=op.f("attempts_redo_reason_check")
        ),
        sa.CheckConstraint(
            "NOT (is_main AND state = 'redo')", name=op.f("attempts_main_not_redo_check")
        ),
        sa.CheckConstraint(
            "char_length(redo_reason) <= 2000 AND redo_reason ~ '[^[:space:]]'",
            name=op.f("attempts_redo_reason_text_check"),
        ),
        sa.CheckConstraint(
            "state IN ('in_progress', 'done', 'redo')", name=op.f("attempts_state_check")
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_id"],
            ["accounts.id"],
            name=op.f("attempts_confirmed_by_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["performed_by_id"],
            ["accounts.id"],
            name=op.f("attempts_performed_by_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["piece_id", "sample_id", "done_on"],
            ["pieces.id", "pieces.sample_id", "pieces.kind"],
            name=op.f("attempts_piece_id_sample_id_done_on_fkey"),
            onupdate="CASCADE",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sample_id", "series_id"],
            ["samples.id", "samples.series_id"],
            name=op.f("attempts_sample_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["series_step_id", "series_id", "done_on"],
            ["series_steps.id", "series_steps.series_id", "series_steps.done_on"],
            name=op.f("attempts_series_step_id_series_id_done_on_fkey"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["synthesis_id", "series_id"],
            ["syntheses.id", "syntheses.series_id"],
            name=op.f("attempts_synthesis_id_series_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("attempts_pkey")),
    )
    op.create_index(
        op.f("attempts_confirmed_by_id_idx"), "attempts", ["confirmed_by_id"], unique=False
    )
    op.create_index(
        "attempts_main_of_sample_key",
        "attempts",
        ["sample_id", "series_step_id"],
        unique=True,
        postgresql_where=sa.text("is_main"),
    )
    op.create_index(
        "attempts_main_of_synthesis_key",
        "attempts",
        ["synthesis_id", "series_step_id"],
        unique=True,
        postgresql_where=sa.text("is_main"),
    )
    op.create_index(
        op.f("attempts_performed_by_id_idx"), "attempts", ["performed_by_id"], unique=False
    )
    op.create_index(op.f("attempts_piece_id_idx"), "attempts", ["piece_id"], unique=False)
    op.create_index(op.f("attempts_sample_id_idx"), "attempts", ["sample_id"], unique=False)
    op.create_index(
        op.f("attempts_series_step_id_idx"), "attempts", ["series_step_id"], unique=False
    )
    op.create_index(op.f("attempts_synthesis_id_idx"), "attempts", ["synthesis_id"], unique=False)
    _add_step_types()
    # A type stays as it is, because it says what a step needs to be done. Without `code`, the API
    # can add only types of a workspace.
    op.execute("GRANT SELECT ON step_types TO sample_hub_api")
    op.execute(
        "GRANT INSERT (workspace_id, name, kind, result, unit_id, done_on)"
        " ON step_types TO sample_hub_api"
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON series_steps TO sample_hub_api")
    op.execute(
        "GRANT UPDATE (name, done_on, position, is_optional, is_hidden, updated_at)"
        " ON series_steps TO sample_hub_api"
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON step_requirements, skipped_steps TO sample_hub_api")
    # An attempt is not deleted to correct it, and the API cannot move it to another step or piece.
    op.execute("GRANT SELECT, INSERT ON attempts TO sample_hub_api")
    op.execute(
        "GRANT UPDATE (state, redo_reason, is_main, is_in_history, performed_by_id, started_at,"
        " confirmed_by_id, confirmed_at, version, updated_at) ON attempts TO sample_hub_api"
    )


def _add_step_types() -> None:
    for code, name, kind, result, unit, done_on in STEP_TYPES:
        op.get_bind().execute(
            sa.text(
                "INSERT INTO step_types (code, name, kind, result, unit_id, done_on)"
                " VALUES (:code, :name, :kind, :result,"
                " (SELECT id FROM units WHERE symbol = :unit), :done_on)"
            ),
            {
                "code": code,
                "name": name,
                "kind": kind,
                "result": result,
                "unit": unit,
                "done_on": done_on,
            },
        )


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM series_steps)
                OR EXISTS (SELECT FROM step_types WHERE workspace_id IS NOT NULL)
            THEN
                RAISE EXCEPTION 'There are steps or step types, and they would be lost';
            END IF;
        END $$
        """
    )
    op.drop_index(op.f("attempts_synthesis_id_idx"), table_name="attempts")
    op.drop_index(op.f("attempts_series_step_id_idx"), table_name="attempts")
    op.drop_index(op.f("attempts_sample_id_idx"), table_name="attempts")
    op.drop_index(op.f("attempts_piece_id_idx"), table_name="attempts")
    op.drop_index(op.f("attempts_performed_by_id_idx"), table_name="attempts")
    op.drop_index(
        "attempts_main_of_synthesis_key", table_name="attempts", postgresql_where=sa.text("is_main")
    )
    op.drop_index(
        "attempts_main_of_sample_key", table_name="attempts", postgresql_where=sa.text("is_main")
    )
    op.drop_index(op.f("attempts_confirmed_by_id_idx"), table_name="attempts")
    op.drop_table("attempts")
    op.drop_constraint(op.f("pieces_id_sample_id_kind_key"), "pieces", type_="unique")
    op.drop_index(op.f("skipped_steps_series_step_id_idx"), table_name="skipped_steps")
    op.drop_table("skipped_steps")
    op.drop_index(op.f("step_requirements_required_step_id_idx"), table_name="step_requirements")
    op.drop_table("step_requirements")
    op.drop_index(op.f("series_steps_step_type_id_idx"), table_name="series_steps")
    op.drop_index(op.f("series_steps_series_id_idx"), table_name="series_steps")
    op.drop_index(
        "series_steps_name_key",
        table_name="series_steps",
        postgresql_where=sa.text("NOT is_hidden"),
    )
    op.drop_table("series_steps")
    op.drop_index(op.f("step_types_unit_id_idx"), table_name="step_types")
    op.drop_index(
        "step_types_name_key", table_name="step_types", postgresql_nulls_not_distinct=True
    )
    op.drop_table("step_types")
