"""Requests and responses about series."""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from math import prod
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from sample_hub_api.domains.series.cell import CellAttempt, CellDetails, CellPiece
from sample_hub_api.domains.series.matrix import MatrixRow
from sample_hub_api.domains.series.samples import MAX_NEW_SAMPLES, CreatedSample, LabelPattern
from sample_hub_api.domains.series.service import MAX_PARAMETERS
from sample_hub_api.shared.access.roles import Role
from sample_hub_api.shared.db.attempts import AttemptState
from sample_hub_api.shared.db.quantities import UNIT_SYMBOL_MAX_LENGTH
from sample_hub_api.shared.db.samples import FORMULA_MAX_LENGTH, LABEL_MAX_LENGTH, GroupAccess
from sample_hub_api.shared.db.steps import DoneOn
from sample_hub_api.shared.formula import FormulaError, FormulaProblem, check_formula
from sample_hub_api.shared.progress.cells import CellStatus
from sample_hub_api.shared.progress.series import Completion
from sample_hub_api.shared.schemas import NameText, ResponseModel, check_one_line
from sample_hub_api.shared.step_plans import (
    MAX_STEPS,
    NewStep,
    check_no_circle,
    check_required_steps_exist,
)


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

    `group_access` says what members of the workspace may do without a role of their own in the
    series: `none` closes it to them, and `edit` lets those change it who may change data in the
    workspace. `can_edit` says whether this person may change the series, and `can_manage` whether
    they may decide who has access, so that the web app shows the buttons for it. The latter never
    in a personal workspace, which is open to nobody else. `version` goes up with every change, also
    of a parameter or a step.
    """

    id: UUID
    name: str
    formula: str | None
    owner: SeriesOwner
    parameters: list[SeriesParameterSummary]
    steps: list[SeriesStepSummary]
    group_access: GroupAccess
    version: int
    can_edit: bool
    can_manage: bool


class SeriesMemberSummary(ResponseModel):
    """A member of the workspace and their access to the series.

    `role` is the one that applies: the higher one of `direct_role` and `group_role`. Null means
    that the series is closed to this person. `direct_role` was given in the series itself and stays
    when the series is closed. `group_role` comes from the workspace and ends when it is
    closed.
    """

    account_id: UUID
    name: str
    email: str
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


# The same characters as in LABEL_CHARACTERS_CHECK, which the database refuses.
_HIDDEN_CHARACTER = re.compile("[\u00a0\u00ad\u2000-\u206f\u2212\u3000\ufeff]")
_NUMBER_PLACE = re.compile("#+")
MAX_FIRST_NUMBER = 999_999
# Leaves room for a number with more digits than the pattern has places.
LABEL_PATTERN_MAX_LENGTH = LABEL_MAX_LENGTH - 10


def _check_label_pattern(pattern: str) -> str:
    # Before normalizing, so that the position is the one in the typed text.
    hidden = _HIDDEN_CHARACTER.search(check_one_line(pattern))
    if hidden:
        raise PydanticCustomError(
            "label_character",
            "This space, dash or invisible character is not allowed in a sample ID",
            {"position": hidden.start()},
        )
    if len(_NUMBER_PLACE.findall(pattern)) != 1:
        raise PydanticCustomError("label_number", "The pattern needs one place for the number")
    pattern = unicodedata.normalize("NFC", pattern)
    if len(pattern) > LABEL_PATTERN_MAX_LENGTH:  # a few characters become two or three
        raise PydanticCustomError("string_too_long", "The pattern is too long")
    return pattern


LabelPatternText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=LABEL_PATTERN_MAX_LENGTH),
    AfterValidator(_check_label_pattern),
]


def split_label_pattern(pattern: str) -> LabelPattern:
    before, place, after = re.split("(#+)", pattern)
    return LabelPattern(before, len(place), after)


# Text, because a JSON number would lose the decimal places: 0.10 would become 0.1. The exponent is
# short, so that no value is too large to calculate with.
ValueText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=50,
        pattern=r"^[+-]?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]{1,3})?$",
    ),
]


def _check_values(values: list[str]) -> list[str]:
    if len({Decimal(value) for value in values}) < len(values):
        raise PydanticCustomError("repeated_value", "The parameter has the same value twice")
    return values


class GridValues(BaseModel):
    """The values of one parameter."""

    model_config = ConfigDict(extra="forbid")

    values: Annotated[
        list[ValueText],
        AfterValidator(_check_values),
        Field(
            min_length=1,
            max_length=MAX_NEW_SAMPLES,
            description="In the unit of the parameter, as text with a decimal point. The decimal "
            "places are kept: `0.10` stays `0.10`, but both are the same value. One that occurs "
            "twice is refused with `repeated_value`, and one that is too large or too small to "
            "calculate with, with `value_out_of_range`.",
        ),
    ]

    @property
    def parameter_key(self) -> UUID | int:
        """What names the parameter in the request."""
        raise NotImplementedError


class GridParameterValues(GridValues):
    parameter_id: UUID

    @property
    def parameter_key(self) -> UUID:
        return self.parameter_id


class NewParameterValues(GridValues):
    parameter: Annotated[
        int,
        Field(ge=0, description="The index in the `parameters` of the new series, counted from 0."),
    ]

    @property
    def parameter_key(self) -> int:
        return self.parameter


class SampleGrid[Values: GridValues](BaseModel):
    model_config = ConfigDict(extra="forbid")

    label_pattern: Annotated[
        LabelPatternText,
        Field(
            description="The sample IDs, with `#` for each digit of the number: `ABC-###` gives "
            "`ABC-001`. A longer number takes more digits. A pattern without exactly one place for "
            "the number is refused with `label_number`, and an invisible or special character with "
            "`label_character` and its `position`."
        ),
    ]
    first_number: Annotated[int, Field(ge=0, le=MAX_FIRST_NUMBER)] = 1
    parameters: Annotated[
        list[Values],
        Field(
            max_length=MAX_PARAMETERS,
            description="One sample is created for each combination of the values. The last "
            "parameter changes first. A parameter of the series that is missing here stays "
            "unknown in the new samples. One that the series does not have is refused with "
            "`unknown_parameter`, one that is named twice with `repeated_parameter`, and more than "
            f"{MAX_NEW_SAMPLES} combinations with `too_many_samples`.",
        ),
    ]
    left_out: Annotated[
        list[list[int]],
        Field(
            max_length=MAX_NEW_SAMPLES,
            description="Combinations without a sample. Each is the index of a value for every "
            "parameter of the request, counted from 0: `[19, 3]` is the 20th value of the first "
            "and the 4th of the second. They take no number. A combination that does not exist is "
            "refused with `unknown_combination`, and leaving out all of them with `no_samples`.",
        ),
    ] = []

    @field_validator("parameters")
    @classmethod
    def _check_grid(cls, parameters: list[Values]) -> list[Values]:
        if len({parameter.parameter_key for parameter in parameters}) < len(parameters):
            raise PydanticCustomError("repeated_parameter", "A parameter is named twice")
        if prod(len(parameter.values) for parameter in parameters) > MAX_NEW_SAMPLES:
            raise PydanticCustomError("too_many_samples", "There are too many combinations")
        return parameters

    @field_validator("left_out")
    @classmethod
    def _check_left_out(cls, left_out: list[list[int]], info: ValidationInfo) -> list[list[int]]:
        if "parameters" not in info.data:  # wrong itself, which is reported already
            return left_out
        counts = [len(parameter.values) for parameter in info.data["parameters"]]
        for indexes in left_out:
            if len(indexes) != len(counts) or not all(
                0 <= index < count for index, count in zip(indexes, counts, strict=True)
            ):
                raise PydanticCustomError("unknown_combination", "There is no such combination")
        if len({tuple(indexes) for indexes in left_out}) == prod(counts):
            raise PydanticCustomError("no_samples", "All combinations are left out")
        return left_out

    def split_label_pattern(self) -> LabelPattern:
        return split_label_pattern(self.label_pattern)


class FirstSamples(SampleGrid[NewParameterValues]):
    """The samples that are created together with their series."""


def _check_parameters_exist(
    samples: FirstSamples | None, info: ValidationInfo
) -> FirstSamples | None:
    if samples is None or "parameters" not in info.data:  # wrong itself, which is reported already
        return samples
    count = len(info.data["parameters"])
    if any(parameter.parameter >= count for parameter in samples.parameters):
        raise PydanticCustomError("unknown_parameter", "The new series has no such parameter")
    return samples


class NewSeries(SeriesText):
    """Two parameters with the same name are refused with the code `repeated_name`.

    A list of steps is refused with `unknown_step` if a step waits for one that is not in the list,
    and with `circular_steps` if steps wait for each other, so that none of them could ever start.
    """

    parameters: Annotated[
        list[NewParameter],
        AfterValidator(_check_names),
        Field(max_length=MAX_PARAMETERS, description="Can be empty. All are equal."),
    ]
    steps: Annotated[
        list[NewStep],
        Field(
            max_length=MAX_STEPS,
            description="In the order of the columns, which says nothing about what has to be "
            "done first. Can be empty. To start with a template, send its steps without the extra "
            "ones that the person did not add. The series does not remember the template.",
        ),
        # After the limit, because the time for a circle grows with the square of the length.
        AfterValidator(check_required_steps_exist),
        AfterValidator(check_no_circle),
    ]
    samples: Annotated[
        FirstSamples | None,
        AfterValidator(_check_parameters_exist),
        Field(description="Null for a series that starts without samples."),
    ] = None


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


class NewSamples(SampleGrid[GridParameterValues]):
    """`version` is the one of the series."""

    copy_from_sample_id: Annotated[
        UUID | None,
        Field(
            description="A sample of any series in the workspace that this person may see. The new "
            "samples get its storage place, its tags and its person in charge, if that person may "
            "see this series. The composition is not copied, because it depends on the parameters. "
            "Any other ID is refused with `unknown_sample`."
        ),
    ] = None
    version: int


class SampleValue(ResponseModel):
    """In the unit of the parameter, as text with the decimal places that were typed."""

    parameter_id: UUID
    value: str

    @classmethod
    def list_of(cls, values: Mapping[UUID, Decimal]) -> list[Self]:
        return [
            cls(parameter_id=parameter_id, value=f"{value:f}")
            for parameter_id, value in values.items()
        ]


class CreatedSampleSummary(ResponseModel):
    """`label` is the sample ID that people write on the container."""

    id: UUID
    label: str
    values: list[SampleValue]

    @classmethod
    def of(cls, sample: CreatedSample) -> Self:
        return cls(id=sample.id, label=sample.label, values=SampleValue.list_of(sample.values))


class CompletionSummary(ResponseModel):
    """`done` of `total` steps, counted for each sample. Skipped steps and dropped samples do not
    count. `percent` is rounded, but 100 only when everything is done, and null if nothing counts.
    """

    done: int
    total: int
    percent: int | None

    @classmethod
    def of(cls, completion: Completion) -> Self:
        return cls(done=completion.done, total=completion.total, percent=completion.percent)


class MatrixCellSummary(ResponseModel):
    """`waits_for` has the steps that have to be done before this one can be. An empty list means
    that it can be done now, begun or not. Null means that nothing is left to do: the step is done
    or skipped, or the sample is dropped.
    """

    status: CellStatus
    waits_for: list[UUID] | None


class MatrixStepSummary(ResponseModel):
    """`id` is one of `steps` of the series. An optional step has a number here, but does not count
    in the one of the series or of a sample.
    """

    id: UUID
    completion: CompletionSummary


class MatrixSampleSummary(ResponseModel):
    """`label` is the sample ID that people write on the container, and `composition` the nominal
    one. A parameter that is missing in `values` is not known for this sample. A dropped sample has
    a `drop_reason` and its `completion` is null; for any other `drop_reason` is null. `cells` has
    one cell for each of `steps` of the matrix, in the same order.
    """

    id: UUID
    label: str
    composition: str | None
    drop_reason: str | None
    values: list[SampleValue]
    completion: CompletionSummary | None
    cells: list[MatrixCellSummary]

    @classmethod
    def of(cls, row: MatrixRow) -> Self:
        return cls(
            id=row.sample.id,
            label=row.sample.label,
            composition=row.sample.composition,
            drop_reason=row.sample.drop_reason,
            values=SampleValue.list_of(row.values),
            completion=CompletionSummary.of(row.completion) if row.completion else None,
            cells=[
                MatrixCellSummary(
                    status=cell.status,
                    waits_for=None if cell.waits_for is None else list(cell.waits_for),
                )
                for cell in row.cells
            ],
        )


class SeriesMatrix(ResponseModel):
    """`steps` are the columns, without the hidden steps that `series` also has. `samples` are in
    the order in which they were created, with the dropped ones.
    """

    series: SeriesSummary
    completion: CompletionSummary
    steps: list[MatrixStepSummary]
    samples: list[MatrixSampleSummary]


class CellAttemptSummary(ResponseModel):
    """One execution of the step. `performed_by` and `confirmed_by` are names, null if unknown or
    not confirmed. A confirmed attempt that was sent to `redo` afterwards keeps its confirmation.
    The attempt that `is_main` is the one that plots read. One that `is_in_history` is no longer
    valid, because an earlier step was repeated, and does not count in the status.
    """

    id: UUID
    state: AttemptState
    redo_reason: str | None
    is_main: bool
    is_in_history: bool
    performed_by: str | None
    started_at: datetime | None
    confirmed_by: str | None
    confirmed_at: datetime | None

    @classmethod
    def list_of(cls, attempts: Sequence[CellAttempt]) -> list[Self]:
        return [
            cls(
                id=attempt.id,
                state=AttemptState(attempt.state),
                redo_reason=attempt.redo_reason,
                is_main=attempt.is_main,
                is_in_history=attempt.is_in_history,
                performed_by=performed_by,
                started_at=attempt.started_at,
                confirmed_by=confirmed_by,
                confirmed_at=attempt.confirmed_at,
            )
            for attempt, performed_by, confirmed_by in attempts
        ]


class CellPieceSummary(ResponseModel):
    """`status` is the one of this piece alone, and null if the piece was replaced, such as a pellet
    after its sintering was repeated. The cell has its status because of the pieces with
    `decides_status`; there is none if the step is to do or skipped. `cut_from` is the label of the
    pellet of a bar or a disc.
    """

    id: UUID
    label: str
    cut_from: str | None
    status: CellStatus | None
    decides_status: bool
    attempts: list[CellAttemptSummary]

    @classmethod
    def of(cls, piece: CellPiece) -> Self:
        return cls(
            id=piece.id,
            label=piece.label,
            cut_from=piece.cut_from,
            status=piece.status,
            decides_status=piece.decides_status,
            attempts=CellAttemptSummary.list_of(piece.attempts),
        )


class CellSynthesisSummary(ResponseModel):
    """The batch that the step is done on, with the number of samples that share it."""

    label: str
    sample_count: int


class MatrixCellDetails(MatrixCellSummary):
    """`status` and `waits_for` are those of the matrix. For a step on pieces, `pieces` has every
    piece of the right kind that the sample has now, and `attempts` is empty. For a step on the
    whole sample or synthesis it is the other way round. `synthesis` is null for a step that is not
    done on the synthesis, and for a sample without one. Attempts are the newest first.
    """

    synthesis: CellSynthesisSummary | None
    pieces: list[CellPieceSummary]
    attempts: list[CellAttemptSummary]

    @classmethod
    def of(cls, cell: CellDetails) -> Self:
        return cls(
            status=cell.status,
            waits_for=None if cell.waits_for is None else list(cell.waits_for),
            synthesis=CellSynthesisSummary(
                label=cell.synthesis.label, sample_count=cell.synthesis.sample_count
            )
            if cell.synthesis
            else None,
            pieces=[CellPieceSummary.of(piece) for piece in cell.pieces],
            attempts=CellAttemptSummary.list_of(cell.attempts),
        )
