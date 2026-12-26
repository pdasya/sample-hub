"""Ready sets of steps that a new series can start from.

They are rows, so that a new one needs no change of the code. The migrations add them.
"""

from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sample_hub_api.shared.db.base import NAME_CHECK, Base
from sample_hub_api.shared.db.steps import DONE_ON_CHECK


class StepTemplate(Base):
    __tablename__ = "step_templates"
    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name="code"),
        CheckConstraint(NAME_CHECK, name="name"),
        Index(
            "step_templates_default_key",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    # What the API calls it. The name is for people.
    code: Mapped[str]
    name: Mapped[str]
    # The one that is chosen for a new series unless a person picks another.
    is_default: Mapped[bool] = mapped_column(server_default=text("false"))

    steps: Mapped[list["TemplateStep"]] = relationship(
        lazy="raise",
        passive_deletes="all",
        order_by="(TemplateStep.position, TemplateStep.id)",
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
