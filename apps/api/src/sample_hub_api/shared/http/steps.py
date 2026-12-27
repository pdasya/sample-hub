"""How a route refuses a list of steps."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from fastapi.exceptions import RequestValidationError

from sample_hub_api.shared.step_plans import RepeatedStepsError, UnknownStepTypesError


@contextmanager
def step_refusals() -> Iterator[None]:
    """Points at each wrong step in the `steps` of the body."""
    try:
        yield
    except UnknownStepTypesError as error:
        raise _wrong_steps(
            error.indexes,
            "step_type_id",
            "unknown_step_type",
            "There is no such step type in this workspace",
        ) from error
    except RepeatedStepsError as error:
        raise _wrong_steps(
            error.indexes, "name", "repeated_step", "An earlier step has the same name"
        ) from error


def _wrong_steps(
    indexes: Sequence[int], field: str, code: str, message: str
) -> RequestValidationError:
    return RequestValidationError(
        [
            {"type": code, "loc": ("body", "steps", index, field), "msg": message}
            for index in indexes
        ]
    )
