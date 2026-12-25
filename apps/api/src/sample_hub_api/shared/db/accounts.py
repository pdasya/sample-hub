"""Accounts, the ways of signing in to them, and sessions.

An account knows nothing about how its person signs in. Each way of signing in has a table of its
own that points at the account, so another way, such as a university sign-in, is one more table.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from sample_hub_api.shared.db.base import Base, TimestampMixin


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("char_length(name) BETWEEN 1 AND 200 AND name = btrim(name)", name="name"),
        # Only what would break the comparison of addresses. Whether an address exists, only a
        # message sent to it can tell. 254 is the longest address that mail can be sent to.
        CheckConstraint(
            r"char_length(email) <= 254 AND email ~ '^[^[:space:]@]+@[^[:space:]@]+$'",
            name="email",
        ),
    )

    name: Mapped[str]
    # Kept as typed. A search compares `func.lower(Account.email)`, which the index below serves.
    email: Mapped[str]


Index("accounts_email_key", func.lower(Account.email), unique=True)


class AccountPassword(TimestampMixin, Base):
    """The password of an account. An account that signs in another way has none."""

    __tablename__ = "account_passwords"
    __table_args__ = (
        UniqueConstraint("account_id"),
        # Refuses a password that was saved without hashing it.
        CheckConstraint("starts_with(password_hash, '$argon2id$')", name="password_hash"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    password_hash: Mapped[str]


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
