"""Answers to a code from an email that is refused."""

from http import HTTPStatus

from sample_hub_api.shared.auth.codes import CodeExpiredError, WrongCodeError
from sample_hub_api.shared.errors import ApiError


def refused_code(error: WrongCodeError | CodeExpiredError) -> ApiError:
    if isinstance(error, WrongCodeError):
        return ApiError(HTTPStatus.BAD_REQUEST, "wrong_code", "Wrong code")
    return ApiError(HTTPStatus.GONE, "code_expired", "The code no longer works")
