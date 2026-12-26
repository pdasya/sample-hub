"""Hashing of passwords, and the rules for a new one."""

import asyncio
import unicodedata
from enum import StrEnum

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from argon2.profiles import RFC_9106_LOW_MEMORY
from bad_passwords import is_bad_password

_MIN_LENGTH = 15
_SEQUENCES = ("1234567890" * 3, "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")

# Argon2id with 64 MiB of memory. The hash holds its parameters, so they can be raised later.
_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)

# Each hash takes 64 MiB, so a flood of requests could otherwise use up the memory of the server.
_free_hashers = asyncio.Semaphore(4)


class PasswordWeakness(StrEnum):
    """Why a new password is refused. The values are codes in the `details` of an error."""

    AGAINST_THE_RULES = "weak_password"
    WELL_KNOWN = "known_password"


def hash_password(password: str) -> str:
    """Slow on purpose, so `async def` uses `hash_in_thread`."""
    return _hasher.hash(normalize_password(password))


async def hash_in_thread(password: str) -> str:
    async with _free_hashers:
        return await asyncio.to_thread(hash_password, password)


async def check_password(password: str, password_hash: str | None) -> bool:
    """Without a hash it takes as long and is False, so the time does not show that none exists."""
    async with _free_hashers:
        return await asyncio.to_thread(_matches, password, password_hash)


def _matches(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        hash_password(password)
        return False
    try:
        return _hasher.verify(password_hash, normalize_password(password))
    except VerifyMismatchError:
        return False


def normalize_password(password: str) -> str:
    # Devices send "é" as one character or as two.
    return unicodedata.normalize("NFC", password)


def _is_predictable(password: str) -> bool:
    """Is one part repeated, such as "passwordpassword", or a piece of a well-known sequence."""
    text = password.lower()
    is_repeated = text in (text + text)[1:-1]
    return is_repeated or any(text in row or text[::-1] in row for row in _SEQUENCES)


def _is_well_known(password: str) -> bool:
    """Is on the list of common and leaked passwords, also in small letters or without spaces.

    The list is a part of the installed package, so nothing about the password leaves the server.
    """
    lower = password.lower()
    spellings = {password, lower, "".join(lower.split())}
    return any(is_bad_password(text) for text in spellings if len(text) >= _MIN_LENGTH)


def find_password_weakness(password: str, *, email: str | None) -> PasswordWeakness | None:
    """The rules for a new password. None if it follows them."""
    text = normalize_password(password)
    is_email = email is not None and text.lower() == email.lower()
    if len(text) < _MIN_LENGTH or is_email or _is_predictable(text):
        return PasswordWeakness.AGAINST_THE_RULES
    return PasswordWeakness.WELL_KNOWN if _is_well_known(text) else None
