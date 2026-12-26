"""Requests and responses about series."""

from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from sample_hub_api.shared.db.samples import FORMULA_MAX_LENGTH, UNIT_MAX_LENGTH
from sample_hub_api.shared.formula import FormulaError, check_formula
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

# Any text for now. #37 brings the units that exist.
UnitText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=UNIT_MAX_LENGTH),
    AfterValidator(check_one_line),
]


class SeriesOwner(ResponseModel):
    account_id: UUID
    name: str


class SeriesParameterSummary(ResponseModel):
    """`unit` is null for a number without one. `value_count` says how many samples have a value."""

    id: UUID
    name: str
    unit: str | None
    value_count: int


class SeriesSummary(ResponseModel):
    """`parameters` are in the order in which they were added, and none is the main one.

    `can_edit` says whether this person may change the series, so that the web app shows the
    buttons for it. `version` goes up with every change, also of a parameter.
    """

    id: UUID
    name: str
    formula: str | None
    owner: SeriesOwner
    parameters: list[SeriesParameterSummary]
    version: int
    can_edit: bool


class NewParameter(BaseModel):
    """`unit` is null for a number without one, and cannot be changed later."""

    model_config = ConfigDict(extra="forbid")

    name: NameText
    unit: UnitText | None


def _check_names(parameters: list[NewParameter]) -> list[NewParameter]:
    if len({parameter.name for parameter in parameters}) < len(parameters):
        raise PydanticCustomError("repeated_name", "Two parameters have the same name")
    return parameters


class SeriesText(BaseModel):
    """`formula` is the general one, such as `Bi2-xSbxTe3`, or null if the samples have none in
    common. It is kept as typed.

    Variables are x, y, z and Greek letters, others with an underscore, as in `Bi2-aSb_aTe3`. An
    amount can also be written as `(2-x)`, `_{2-x}` or with subscript characters. If the formula
    cannot be read, the detail has the `position` and one of the codes `formula_unknown_element`,
    `formula_cyrillic_letter`, `formula_bracket`, `formula_amount`, `formula_decimal_comma` and
    `formula_character`.
    """

    model_config = ConfigDict(extra="forbid")

    name: NameText
    formula: FormulaText | None


class NewSeries(SeriesText):
    """Two parameters with the same name are refused with the code `repeated_name`."""

    parameters: Annotated[
        list[NewParameter],
        AfterValidator(_check_names),
        Field(description="Any number, also none. All are equal."),
    ]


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
