"""Hashing of passwords."""

import asyncio
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from argon2.profiles import RFC_9106_LOW_MEMORY

_MIN_LENGTH = 15
_SEQUENCES = ("1234567890" * 3, "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")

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


def _is_predictable(password: str) -> bool:
    """Is one part repeated, such as "passwordpassword", or a piece of a well-known sequence."""
    text = password.lower()
    is_repeated = text in (text + text)[1:-1]
    return is_repeated or any(text in row or text[::-1] in row for row in _SEQUENCES)


def is_weak_password(password: str, *, email: str | None) -> bool:
    """The rules for a new password."""
    text = normalize_password(password)
    is_email = email is not None and text.lower() == email.lower()
    return len(text) < _MIN_LENGTH or is_email or _is_predictable(text)
