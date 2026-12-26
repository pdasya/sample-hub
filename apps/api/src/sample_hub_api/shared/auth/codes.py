"""Codes of 6 digits that an email brings, to show that its reader owns the address."""

import secrets
from datetime import timedelta

CODE_LIFETIME = timedelta(minutes=15)
CODE_LIFETIME_MINUTES = int(CODE_LIFETIME.total_seconds() // 60)
MAX_CODE_ATTEMPTS = 5


class WrongCodeError(Exception):
    pass


class CodeExpiredError(Exception):
    """Too old, used, or entered wrongly too often."""


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06}"
