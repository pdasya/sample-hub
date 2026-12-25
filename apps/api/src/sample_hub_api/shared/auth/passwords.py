"""Hashing of passwords."""

import asyncio
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from argon2.profiles import RFC_9106_LOW_MEMORY

# Argon2id with 64 MiB of memory. The hash holds its parameters, so they can be raised later.
_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)

# Each check takes 64 MiB, so a flood of sign-ins could otherwise use up the memory of the server.
_free_checks = asyncio.Semaphore(4)


def hash_password(password: str) -> str:
    """Slow on purpose, so `async def` calls it in a thread."""
    return _hasher.hash(_normalize(password))


async def check_password(password: str, password_hash: str | None) -> bool:
    """Without a hash it takes as long and is False, so the time does not show that none exists."""
    async with _free_checks:
        return await asyncio.to_thread(_matches, password, password_hash)


def _matches(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        hash_password(password)
        return False
    try:
        return _hasher.verify(password_hash, _normalize(password))
    except VerifyMismatchError:
        return False


def _normalize(password: str) -> str:
    # Devices send "é" as one character or as two.
    return unicodedata.normalize("NFC", password)
