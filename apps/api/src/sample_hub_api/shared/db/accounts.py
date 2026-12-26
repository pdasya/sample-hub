"""Accounts, the ways of signing in to them, sessions, known browsers, signing up, and resetting a
password.

An account knows nothing about how its person signs in. The password is in one table that points at
the account, and the accounts at other services, such as Google, are in another.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Dialect,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from sample_hub_api.shared.db.base import NAME_CHECK, Base, TimestampMixin

EMAIL_MAX_LENGTH = 254
EMAIL_PATTERN = "^[!-?A-~]+@[!-?A-~]+$"

# Visible ASCII only: with an invisible or lookalike character, two addresses that look the same
# could each have an account. 254 is the longest address that mail can be sent to.
EMAIL_CHECK = f"char_length(email) <= {EMAIL_MAX_LENGTH} AND email ~ '{EMAIL_PATTERN}'"


class Account(TimestampMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(EMAIL_CHECK, name="email"),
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
    """The password of an account. An account that was created with another service has none."""

    __tablename__ = "account_passwords"
    __table_args__ = (
        UniqueConstraint("account_id"),
        # The last guard, for SQL that does not go through Argon2idHash.
        CheckConstraint("starts_with(password_hash, '$argon2id$')", name="password_hash"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    password_hash: Mapped[str] = mapped_column(Argon2idHash)


class Provider(StrEnum):
    """A service that people can sign in with instead of a password."""

    GOOGLE = "google"

    @property
    def label(self) -> str:
        """As the service writes its own name."""
        return _PROVIDER_LABELS[self]


_PROVIDER_LABELS = {Provider.GOOGLE: "Google"}
_PROVIDER_CHECK = f"provider IN ({', '.join(f"'{provider}'" for provider in Provider)})"
_SUBJECT_CHECK = "char_length(subject) BETWEEN 1 AND 255"


class ExternalAccount(Base):
    """An account at another service that signs in to an account here.

    One person can have several, but each opens only one account.
    """

    __tablename__ = "external_accounts"
    __table_args__ = (
        UniqueConstraint("provider", "subject"),
        CheckConstraint(_PROVIDER_CHECK, name="provider"),
        CheckConstraint(_SUBJECT_CHECK, name="subject"),
        Index(None, "account_id"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    provider: Mapped[str]
    # The permanent identifier at the service (`sub`). Never the email address, which can change
    # and be given to someone else.
    subject: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ExternalSignIn(Base):
    """One browser on its way through signing in at another service.

    The identity is empty until the service has answered. The row is deleted when the person is
    signed in, so it is kept longer only if the address still has to be confirmed, or belongs to an
    account that the person has to sign in to first.
    """

    __tablename__ = "external_sign_ins"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash"),
        CheckConstraint(_PROVIDER_CHECK, name="provider"),
        CheckConstraint(
            "num_nulls(subject, name, email) = 3"
            " OR (num_nulls(subject, name, email) = 0 AND is_answered)",
            name="identity",
        ),
        CheckConstraint("email IS NOT NULL OR NOT is_email_confirmed", name="is_email_confirmed"),
        CheckConstraint(_SUBJECT_CHECK, name="subject"),
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(EMAIL_CHECK, name="email"),
        CheckConstraint("starts_with(code_hash, '$argon2id$')", name="code_hash"),
        CheckConstraint("code_attempts >= 0", name="code_attempts"),
        CheckConstraint("num_nulls(code_hash, code_expires_at) <> 1", name="code"),
    )

    # SHA-256 of the token in the cookie of this browser. What is sent to the service is derived
    # from the token too, so a copy of the database continues nobody's sign-in.
    token_hash: Mapped[bytes]
    provider: Mapped[str]
    # Set before the answer is checked, so that it counts once.
    is_answered: Mapped[bool] = mapped_column(server_default=text("false"))
    subject: Mapped[str | None]
    name: Mapped[str | None]
    email: Mapped[str | None]
    is_email_confirmed: Mapped[bool] = mapped_column(server_default=text("false"))
    # Only for an address that the service does not vouch for.
    code_hash: Mapped[str | None] = mapped_column(Argon2idHash)
    code_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    code_expires_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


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


class KnownBrowser(Base):
    """One browser that has signed in to one account before, and its attempts since then."""

    __tablename__ = "known_browsers"
    __table_args__ = (
        UniqueConstraint("token_hash"),
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash"),
        CheckConstraint("expires_at > created_at", name="expires_at"),
        CheckConstraint(
            "(attempts = 0 AND attempts_reset_at IS NULL)"
            " OR (attempts > 0 AND attempts_reset_at IS NOT NULL)",
            name="attempts",
        ),
        Index(None, "account_id"),
    )

    account_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    # SHA-256 of the token in the cookie: a copy of the database makes no browser known.
    token_hash: Mapped[bytes]
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    attempts_reset_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class SignUp(Base):
    """Someone who asked for an account and has not yet entered the code sent to the address.

    The account is created only by the right code, so every account has a confirmed address. Two
    sign-ups can have the same address, each with a password and a code of its own: nobody can
    replace the password of someone else who is signing up.
    """

    __tablename__ = "sign_ups"
    __table_args__ = (
        CheckConstraint(NAME_CHECK, name="name"),
        CheckConstraint(EMAIL_CHECK, name="email"),
        CheckConstraint("starts_with(password_hash, '$argon2id$')", name="password_hash"),
        CheckConstraint("starts_with(code_hash, '$argon2id$')", name="code_hash"),
        CheckConstraint("code_attempts >= 0", name="code_attempts"),
    )

    name: Mapped[str]
    email: Mapped[str]
    password_hash: Mapped[str] = mapped_column(Argon2idHash)
    # Slow to compute like a password: all codes could be tried against a fast hash in a moment.
    code_hash: Mapped[str] = mapped_column(Argon2idHash)
    code_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    code_expires_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PasswordReset(Base):
    """Someone who asked for a new password and has not yet entered the code from the email.

    An address without an account gets a row too, so that the answers do not differ. Its code is
    never sent.
    """

    __tablename__ = "password_resets"
    __table_args__ = (
        CheckConstraint(EMAIL_CHECK, name="email"),
        CheckConstraint("starts_with(code_hash, '$argon2id$')", name="code_hash"),
        CheckConstraint("code_attempts >= 0", name="code_attempts"),
    )

    email: Mapped[str]
    code_hash: Mapped[str] = mapped_column(Argon2idHash)
    code_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    code_expires_at: Mapped[datetime]


class AttemptsMixin:
    """Counts attempts with one address. Addresses without an account are counted too, or the limit
    would show which ones have one.
    """

    # SHA-256 of the address in lower case. Strangers and typing errors end up here as well, and
    # their addresses are nobody's business.
    email_hash: Mapped[bytes]
    attempts: Mapped[int]
    resets_at: Mapped[datetime]


class SignInAttempts(AttemptsMixin, Base):
    """How often someone tried to sign in with one address since the last success.

    Without the attempts of browsers that are known for the account.
    """

    __tablename__ = "sign_in_attempts"
    __table_args__ = (
        UniqueConstraint("email_hash"),
        CheckConstraint("octet_length(email_hash) = 32", name="email_hash"),
        CheckConstraint("attempts > 0", name="attempts"),
    )


class EmailAttempts(AttemptsMixin, Base):
    """How often an email to one mailbox was asked for."""

    __tablename__ = "email_attempts"
    __table_args__ = (
        UniqueConstraint("email_hash"),
        CheckConstraint("octet_length(email_hash) = 32", name="email_hash"),
        CheckConstraint("attempts > 0", name="attempts"),
    )


class PasswordResetAttempts(AttemptsMixin, Base):
    """How often a code for a new password was entered for one address since the last right one."""

    __tablename__ = "password_reset_attempts"
    __table_args__ = (
        UniqueConstraint("email_hash"),
        CheckConstraint("octet_length(email_hash) = 32", name="email_hash"),
        CheckConstraint("attempts > 0", name="attempts"),
    )
