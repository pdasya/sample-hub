"""Random tokens that a browser keeps in its cookies. The database holds only their hashes."""

import hashlib
import secrets
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BrowserTokens:
    """What a browser sent. Anyone can send anything, so nothing here is proven yet."""

    session: str | None = None
    # One for each account that has signed in there.
    known: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SignedInTokens:
    """What a browser gets when someone signs in there. It cannot be read again."""

    session: str
    known: tuple[str, ...]


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    # A fast hash is enough: unlike a password, 256 random bits cannot be guessed.
    return hashlib.sha256(token.encode()).digest()
