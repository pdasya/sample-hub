"""Hashing of passwords."""

import unicodedata

from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY

# Argon2id with 64 MiB of memory. The hash holds its parameters, so they can be raised later.
_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)


def hash_password(password: str) -> str:
    """Slow on purpose, so `async def` calls it in a thread."""
    # Devices send "é" as one character or as two. A check of the password needs the same step.
    return _hasher.hash(unicodedata.normalize("NFC", password))
