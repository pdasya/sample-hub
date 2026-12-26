"""Requests and responses about series."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from sample_hub_api.domains.series.service import MAX_PARAMETERS
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.quantities import UNIT_SYMBOL_MAX_LENGTH
from sample_hub_api.shared.db.samples import FORMULA_MAX_LENGTH, GroupAccess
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


class SeriesSummary(ResponseModel):
    """`parameters` are in the order in which they were added, and none is the main one.

    `group_access` says what members of the workspace may do without a role of their own in the
    series: `none` closes it to them, and `edit` lets those change it who may change data in the
    workspace. `can_edit` says whether this person may change the series, and `can_manage` whether
    they may decide who has access, so that the web app shows the buttons for it. The latter never
    in a personal workspace, which is open to nobody else. `version` goes up with every change, also
    of a parameter.
    """

    id: UUID
    name: str
    formula: str | None
    owner: SeriesOwner
    parameters: list[SeriesParameterSummary]
    group_access: GroupAccess
    version: int
    can_edit: bool
    can_manage: bool


class SeriesMemberSummary(ResponseModel):
    """A member of the workspace and their access to the series.

    `role` is the one that applies: the higher one of `direct_role` and `group_role`. Null means
    that the series is closed to this person. `direct_role` was given in the series itself and stays
    when the series is closed. `group_role` comes from the workspace. It is `owner` for the owners
    of the workspace if the owner of the series has left it, and that stays too.
    """

    account_id: UUID
    name: str
    role: Role | None
    direct_role: Role | None
    group_role: Role | None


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
    """Two parameters with the same name are refused with the code `repeated_name`."""

    parameters: Annotated[
        list[NewParameter],
        AfterValidator(_check_names),
        Field(max_length=MAX_PARAMETERS, description="Can be empty. All are equal."),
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


class GroupAccessChange(BaseModel):
    """`version` is the one of the series."""

    model_config = ConfigDict(extra="forbid")

    group_access: GroupAccess
    version: int


class SeriesRoleChange(BaseModel):
    """`previous_role` is the `direct_role` that was shown before, null if there was none."""

    model_config = ConfigDict(extra="forbid")

    role: Literal[Role.EDITOR, Role.VIEWER]
    previous_role: Literal[Role.EDITOR, Role.VIEWER] | None
