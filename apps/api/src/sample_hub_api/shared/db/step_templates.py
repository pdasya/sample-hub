"""Sets of steps that a new series can start from.

Every workspace has its own and can change everything in them. It starts with copies of the ready
ones, which belong to no workspace and which only migrations add.
"""

from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin
from sample_hub_api.shared.db.steps import DONE_ON_CHECK


class StepTemplate(TimestampMixin, Base):
    __tablename__ = "step_templates"
    __table_args__ = (
        UniqueConstraint("code"),
        # The API may not write `code`, so it cannot add a ready template.
        CheckConstraint("(workspace_id IS NULL) = (code IS NOT NULL)", name="ready"),
        CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name="code"),
        CheckConstraint(NAME_CHECK, name="name"),
        Index(
            "step_templates_default_key",
            "workspace_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
            postgresql_where=text("is_default"),
        ),
    )

    # Empty for the ready ones. The database copies those into every new workspace, so they do not
    # keep an otherwise empty workspace from being deleted.
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    # Only of the ready ones. The default does not exist: it keeps the column, which the API may
    # not write, out of the INSERT.
    code: Mapped[str | None] = mapped_column(server_default=FetchedValue())
    name: Mapped[str]
    # The one that is chosen for a new series unless a person picks another.
    is_default: Mapped[bool] = mapped_column(server_default=text("false"))
    # Also goes up when only the steps change.
    version: Mapped[int] = mapped_column(server_default=text("1"))

    steps: Mapped[list["TemplateStep"]] = relationship(
        lazy="raise",
        passive_deletes="all",
        order_by="(TemplateStep.position, TemplateStep.id)",
    )

    __mapper_args__ = {**Base.__mapper_args__, "version_id_col": version}


Index(
    "step_templates_name_key",
    StepTemplate.workspace_id,
    func.lower(StepTemplate.name),
    unique=True,
    postgresql_nulls_not_distinct=True,
)


class TemplateStep(Base):
    """What a step of a series looks like if it comes from this template."""

    __tablename__ = "template_steps"
    __table_args__ = (
        # For the foreign keys of the requirements.
        UniqueConstraint("id", "step_template_id"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(DONE_ON_CHECK, name="done_on"),
        # Adding a type to a new series finds one step for it.
        Index(
            "template_steps_extra_key",
            "step_template_id",
            "step_type_id",
            unique=True,
            postgresql_where=text("is_extra"),
        ),
        Index(None, "step_type_id"),
    )

    step_template_id: Mapped[UUID] = mapped_column(
        ForeignKey("step_templates.id", ondelete="CASCADE")
    )
    step_type_id: Mapped[UUID] = mapped_column(ForeignKey("step_types.id", ondelete="RESTRICT"))
    name: Mapped[str]
    done_on: Mapped[str]
    position: Mapped[int]
    is_optional: Mapped[bool] = mapped_column(server_default=text("false"))
    # Not in a new series unless a person adds it. Says how it fits in then.
    is_extra: Mapped[bool] = mapped_column(server_default=text("false"))

    requirements: Mapped[list["TemplateRequirement"]] = relationship(
        lazy="raise",
        passive_deletes="all",
        foreign_keys="TemplateRequirement.step_id",
        primaryjoin="TemplateStep.id == TemplateRequirement.step_id",
        order_by="TemplateRequirement.id",
    )


Index(
    "template_steps_name_key",
    TemplateStep.step_template_id,
    func.lower(TemplateStep.name),
    unique=True,
)


class TemplateRequirement(Base):
    """`required_step_id` has to be done before `step_id`."""

    __tablename__ = "template_requirements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["step_id", "step_template_id"],
            ["template_steps.id", "template_steps.step_template_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["required_step_id", "step_template_id"],
            ["template_steps.id", "template_steps.step_template_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("step_id", "required_step_id"),
        CheckConstraint("step_id <> required_step_id", name="not_itself"),
        Index(None, "required_step_id"),
    )

    step_template_id: Mapped[UUID]
    step_id: Mapped[UUID]
    required_step_id: Mapped[UUID]
