"""Responses of the health endpoints."""

from typing import Literal

from pydantic import BaseModel

CheckResult = Literal["ok", "unavailable"]


class ReadinessChecks(BaseModel):
    database: CheckResult
    file_store: CheckResult


class Readiness(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks
