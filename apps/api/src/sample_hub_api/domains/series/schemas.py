"""Requests and responses about series."""

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from sample_hub_api.domains.series.service import MAX_ADDED_STEPS, MAX_PARAMETERS
from sample_hub_api.shared.db.quantities import UNIT_SYMBOL_MAX_LENGTH
from sample_hub_api.shared.db.samples import FORMULA_MAX_LENGTH
from sample_hub_api.shared.db.steps import DoneOn
from sample_hub_api.shared.formula import FormulaError, FormulaProblem, check_formula
from sample_hub_api.shared.schemas import NameText, ResponseModel, check_one_line


def _check_formula(formula: str) -> str:
    try:
        check_formula(formula)
    except FormulaError as error:
        raise PydanticCustomError(
            error.problem.value, "{reason}", {"reason": str(error), "position": error.position}
        ) from error
    return formula


FormulaText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=FORMULA_MAX_LENGTH),
    AfterValidator(_check_formula),
]

UnitText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=UNIT_SYMBOL_MAX_LENGTH),
    AfterValidator(check_one_line),
]


class SeriesOwner(ResponseModel):
    account_id: UUID
    name: str


class SeriesParameterSummary(ResponseModel):
    """`quantity` is a code and `unit` a symbol from `/api/quantities`. `value_count` says how many
    samples have a value.
    """

    id: UUID
    name: str
    quantity: str
    unit: str
    value_count: int


class SeriesStepSummary(ResponseModel):
    """`step_type_id` is one from `/step-types` of the workspace.

    `required_step_ids` are the steps that have to be done before this one. An optional step does
    not count in the percentage. A hidden one was removed from the plan and keeps its data.
    """

    id: UUID
    step_type_id: UUID
    name: str
    done_on: DoneOn
    is_optional: bool
    is_hidden: bool
    required_step_ids: list[UUID]


class SeriesSummary(ResponseModel):
    """`parameters` are in the order in which they were added, and none is the main one. `steps`
    are in the order of the columns, which says nothing about what has to be done first.

    `can_edit` says whether this person may change the series, so that the web app shows the
    buttons for it. `version` goes up with every change, also of a parameter or a step.
    """

    id: UUID
    name: str
    formula: str | None
    owner: SeriesOwner
    parameters: list[SeriesParameterSummary]
    steps: list[SeriesStepSummary]
    version: int
    can_edit: bool


class NewParameter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameText
    quantity: Annotated[
        NameText,
        Field(
            description="A code from `/api/quantities`, `number` for a plain number. It cannot be "
            "changed later."
        ),
    ]
    unit: Annotated[
        UnitText,
        Field(
            description="The symbol of a unit of this quantity, `1` for a plain number. Any other "
            "is refused, and the detail of the error has the code `unit_mismatch`. It cannot be "
            "changed later."
        ),
    ]


def _check_names(parameters: list[NewParameter]) -> list[NewParameter]:
    if len({parameter.name for parameter in parameters}) < len(parameters):
        raise PydanticCustomError("repeated_name", "Two parameters have the same name")
    return parameters


FormulaField = Field(
    description="The general formula, such as `Bi2-xSbxTe3`, or null if the samples have none in "
    "common. It is kept as typed. Variables are x, y, z and Greek letters, others need an "
    "underscore before the amount, as in `Bi_{2-a}Sb_aTe3`. An amount can also be written as "
    "`(2-x)` or with subscript characters. Several substances are written as "
    "`(1-x)PbTe-xSrTe`, `Bi2Te3 + 1 wt% Cu` or `SnSe:Na`. "
    "If the formula cannot be read, the detail of the error "
    "has the `position` and one of the codes "
    + ", ".join(f"`{problem}`" for problem in FormulaProblem)
    + "."
)


class SeriesText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NameText
    formula: Annotated[FormulaText | None, FormulaField]


class NewSeries(SeriesText):
    """Two parameters with the same name are refused with the code `repeated_name`.

    Each wrong entry of `added_step_type_ids` is refused with `unknown_step_type`, or with
    `repeated_step` if the series would have two steps with the same name.
    """

    parameters: Annotated[
        list[NewParameter],
        AfterValidator(_check_names),
        Field(max_length=MAX_PARAMETERS, description="Can be empty. All are equal."),
    ]
    step_template_id: Annotated[
        UUID | None,
        Field(
            description="The template from `/step-templates` of the workspace whose steps the "
            "series starts with, or null for an empty list. Any other is refused, and the detail "
            "of the error has the code `unknown_step_template`."
        ),
    ]
    added_step_type_ids: Annotated[
        list[UUID],
        Field(
            max_length=MAX_ADDED_STEPS,
            description="Types from `/step-types` of the workspace. A step of each is added at "
            "the end, in this order. If the template has an extra step of the type, that one is "
            "copied, and it waits for those of its required steps that the series has. Otherwise "
            "the step is as its type says and waits for nothing.",
        ),
    ] = []


class SeriesChange(SeriesText):
    """`version` is the one of the series that the change was made for."""

    version: int


class AddedParameter(NewParameter):
    """`version` is the one of the series."""

    version: int


class ParameterRenaming(BaseModel):
    """`version` is the one of the series."""

    model_config = ConfigDict(extra="forbid")

    name: NameText
    version: int
