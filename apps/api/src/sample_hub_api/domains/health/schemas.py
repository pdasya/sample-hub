"""Responses of the health endpoints."""

from typing import Literal

from sample_hub_api.shared.schemas import ResponseModel

CheckResult = Literal["ok", "unavailable"]


class ReadinessChecks(ResponseModel):
    database: CheckResult
    file_store: CheckResult


class Readiness(ResponseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks
