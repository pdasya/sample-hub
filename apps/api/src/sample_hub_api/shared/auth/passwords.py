"""Hashing of passwords."""

import asyncio
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from argon2.profiles import RFC_9106_LOW_MEMORY

# Argon2id with 64 MiB of memory. The hash holds its parameters, so they can be raised later.
_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)

# Each hash takes 64 MiB, so a flood of requests could otherwise use up the memory of the server.
_free_hashers = asyncio.Semaphore(4)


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
