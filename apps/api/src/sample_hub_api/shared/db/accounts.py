"""Accounts, the ways of signing in to them, and sessions.

An account knows nothing about how its person signs in. Each way of signing in has a table of its
own that points at the account, so another way, such as a university sign-in, is one more table.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Dialect, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from sample_hub_api.shared.db.base import Base, TimestampMixin

EMAIL_MAX_LENGTH = 254
EMAIL_PATTERN = "^[!-?A-~]+@[!-?A-~]+$"


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "char_length(name) BETWEEN 1 AND 200"
            " AND name !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'",
            name="name",
        ),
        # Visible ASCII only: with an invisible or lookalike character, two addresses that look the
        # same could each have an account. 254 is the longest address that mail can be sent to.
        CheckConstraint(
            f"char_length(email) <= {EMAIL_MAX_LENGTH} AND email ~ '{EMAIL_PATTERN}'",
            name="email",
        ),
    )

    name: Mapped[str]
    # Kept as typed. A search compares `func.lower(Account.email)`, which the index below serves.
    email: Mapped[str]


Index("accounts_email_key", func.lower(Account.email), unique=True)


class Argon2idHash(TypeDecorator[str]):
    """Refuses any other text before it is sent.

    A CHECK alone would do it too late: PostgreSQL quotes the refused row, and with it a password
    that was not hashed, in its log and in the error.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        if value is not None and not value.startswith("$argon2id$"):
            raise ValueError("Not an Argon2id hash. The value is left out of this message.")
        return value


class AccountPassword(TimestampMixin, Base):
    """The password of an account. An account that signs in another way has none."""

    __tablename__ = "account_passwords"
    __table_args__ = (
        UniqueConstraint("account_id"),
        # The last guard, for SQL that does not go through Argon2idHash.
        CheckConstraint("starts_with(password_hash, '$argon2id$')", name="password_hash"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    password_hash: Mapped[str] = mapped_column(Argon2idHash)


class AccountSession(Base):
    """One signed-in browser. Signing out deletes the row."""

    __tablename__ = "account_sessions"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash"),
        CheckConstraint("expires_at > created_at", name="expires_at"),
        Index(None, "account_id"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    # SHA-256 of the token in the cookie: a copy of the database lets nobody sign in.
    token_hash: Mapped[bytes]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class SignInAttempts(Base):
    """How often someone tried to sign in with one address since the last success.

    Addresses without an account are counted too, or the limit would show which ones have one.
    """

    __tablename__ = "sign_in_attempts"
    __table_args__ = (
        UniqueConstraint("email_hash"),
        CheckConstraint("octet_length(email_hash) = 32", name="email_hash"),
        CheckConstraint("attempts > 0", name="attempts"),
    )

    # SHA-256 of the address in lower case. Strangers and typing errors end up here as well, and
    # their addresses are nobody's business.
    email_hash: Mapped[bytes]
    attempts: Mapped[int]
    resets_at: Mapped[datetime]
