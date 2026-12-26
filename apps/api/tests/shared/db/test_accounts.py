from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import AsyncSession

from sample_hub_api.shared.auth.passwords import hash_password
from sample_hub_api.shared.db.accounts import (
    Account,
    AccountPassword,
    AccountSession,
    EmailAttempts,
    KnownBrowser,
    PasswordResetAttempts,
)
from sample_hub_api.shared.db.base import Base
from tests.factories import make_account, make_external_account

TOKEN_HASH = sha256(b"invented-token").digest()


def in_an_hour() -> datetime:
    return datetime.now(UTC) + timedelta(hours=1)


async def add(session: AsyncSession, row: Base) -> None:
    session.add(row)
    await session.flush()


@pytest.mark.parametrize("email", ["person@example.com", "Person@Example.com"])
async def test_email_is_unique_regardless_of_letter_case(session: AsyncSession, email: str) -> None:
    await make_account(session, email="person@example.com")

    with pytest.raises(IntegrityError, match="accounts_email_key"):
        await make_account(session, email=email)


async def test_email_keeps_the_letter_case_it_was_typed_in(session: AsyncSession) -> None:
    account = await make_account(session, email="Person@Example.com")

    found = await session.scalar(
        select(Account.email).where(func.lower(Account.email) == func.lower("person@example.COM"))
    )

    assert account.email == found == "Person@Example.com"


@pytest.mark.parametrize(
    "email",
    ["", "person", "@example.com", "person@", " person@example.com", "a@b@example.com", "a\n@b.com"]
    + ["a" * 243 + "@example.com"]
    # Invisible or lookalike: no-break space, zero-width space, control character, Cyrillic letter.
    + ["person@example.com\u00a0", "per\u200bson@example.com", "person\x01@example.com"]
    + ["p\u0435rson@example.com"],
)
async def test_database_refuses_a_malformed_email(session: AsyncSession, email: str) -> None:
    with pytest.raises(IntegrityError, match="accounts_email_check"):
        await make_account(session, email=email)


@pytest.mark.parametrize(
    "name",
    ["", " ", "\t", "\n", " Invented Person", "Invented Person\n", "Invented\nPerson", "a" * 201],
)
async def test_database_refuses_a_blank_or_long_name(session: AsyncSession, name: str) -> None:
    with pytest.raises(IntegrityError, match="accounts_name_check"):
        await make_account(session, name=name)


async def test_account_needs_no_password_and_can_get_one_later(session: AsyncSession) -> None:
    account = await make_account(session)
    signed_in = AccountSession(
        account_id=account.id, token_hash=TOKEN_HASH, expires_at=in_an_hour()
    )
    await add(session, signed_in)

    password = AccountPassword(account_id=account.id, password_hash=hash_password("invented"))
    await add(session, password)

    assert password.account_id == signed_in.account_id == account.id


async def test_unhashed_password_is_refused_without_quoting_it(session: AsyncSession) -> None:
    account = await make_account(session)

    with pytest.raises(StatementError, match="Not an Argon2id hash") as error:
        await add(session, AccountPassword(account_id=account.id, password_hash="invented-secret"))

    assert "invented-secret" not in str(error.value)


async def test_database_refuses_it_too_when_sent_as_plain_sql(session: AsyncSession) -> None:
    account = await make_account(session)
    insert = text("INSERT INTO account_passwords (account_id, password_hash) VALUES (:id, 'plain')")

    with pytest.raises(IntegrityError, match="account_passwords_password_hash_check"):
        await session.execute(insert, {"id": account.id})


async def test_password_needs_an_account(session: AsyncSession) -> None:
    password = AccountPassword(account_id=uuid4(), password_hash=hash_password("invented"))

    with pytest.raises(IntegrityError, match="account_passwords_account_id_fkey"):
        await add(session, password)


async def test_account_has_one_password(session: AsyncSession) -> None:
    account = await make_account(session)
    await add(session, AccountPassword(account_id=account.id, password_hash=hash_password("one")))

    with pytest.raises(IntegrityError, match="account_passwords_account_id_key"):
        await add(
            session, AccountPassword(account_id=account.id, password_hash=hash_password("two"))
        )


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"token_hash": b"invented-token"}, "account_sessions_token_hash_check"),
        ({"expires_at": datetime(2026, 1, 1, tzinfo=UTC)}, "account_sessions_expires_at_check"),
        ({"account_id": uuid4()}, "account_sessions_account_id_fkey"),
    ],
)
async def test_database_refuses_a_wrong_session(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    account = await make_account(session)
    valid = {"account_id": account.id, "token_hash": TOKEN_HASH, "expires_at": in_an_hour()}

    with pytest.raises(IntegrityError, match=constraint):
        await add(session, AccountSession(**{**valid, **values}))


async def test_two_sessions_cannot_share_a_token(session: AsyncSession) -> None:
    for_two = [await make_account(session), await make_account(session)]
    first, second = (
        AccountSession(account_id=account.id, token_hash=TOKEN_HASH, expires_at=in_an_hour())
        for account in for_two
    )
    await add(session, first)

    with pytest.raises(IntegrityError, match="account_sessions_token_hash_key"):
        await add(session, second)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"token_hash": b"invented-token"}, "known_browsers_token_hash_check"),
        ({"expires_at": datetime(2026, 1, 1, tzinfo=UTC)}, "known_browsers_expires_at_check"),
        ({"attempts": 1}, "known_browsers_attempts_check"),
        ({"attempts": -1, "attempts_reset_at": in_an_hour()}, "known_browsers_attempts_check"),
        ({"attempts_reset_at": in_an_hour()}, "known_browsers_attempts_check"),
        ({"account_id": uuid4()}, "known_browsers_account_id_fkey"),
    ],
)
async def test_database_refuses_a_wrong_known_browser(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    account = await make_account(session)
    valid = {"account_id": account.id, "token_hash": TOKEN_HASH, "expires_at": in_an_hour()}

    with pytest.raises(IntegrityError, match=constraint):
        await add(session, KnownBrowser(**{**valid, **values}))


async def test_two_known_browsers_cannot_share_a_token(session: AsyncSession) -> None:
    for_two = [await make_account(session), await make_account(session)]
    first, second = (
        KnownBrowser(account_id=account.id, token_hash=TOKEN_HASH, expires_at=in_an_hour())
        for account in for_two
    )
    await add(session, first)

    with pytest.raises(IntegrityError, match="known_browsers_token_hash_key"):
        await add(session, second)


async def test_deleting_an_account_deletes_what_signs_in_to_it(session: AsyncSession) -> None:
    account = await make_account(session)
    await add(session, AccountPassword(account_id=account.id, password_hash=hash_password("one")))
    await add(
        session,
        AccountSession(account_id=account.id, token_hash=TOKEN_HASH, expires_at=in_an_hour()),
    )
    await add(
        session,
        KnownBrowser(account_id=account.id, token_hash=TOKEN_HASH, expires_at=in_an_hour()),
    )

    await session.delete(account)
    await session.flush()

    assert await session.scalar(select(func.count()).select_from(AccountPassword)) == 0
    assert await session.scalar(select(func.count()).select_from(AccountSession)) == 0
    assert await session.scalar(select(func.count()).select_from(KnownBrowser)) == 0


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"name": " "}, "sign_ups_name_check"),
        ({"email": "person"}, "sign_ups_email_check"),
        ({"password_hash": "plain"}, "sign_ups_password_hash_check"),
        ({"code_hash": "123456"}, "sign_ups_code_hash_check"),
        ({"code_attempts": -1}, "sign_ups_code_attempts_check"),
    ],
)
async def test_database_refuses_a_wrong_sign_up(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    valid = {
        "name": "Invented Person",
        "email": "person@example.com",
        "password_hash": "$argon2id$invented",
        "code_hash": "$argon2id$invented",
        "code_attempts": 0,
    }
    # Plain SQL, because the model refuses a value that is not hashed before it is sent.
    insert = text(
        "INSERT INTO sign_ups"
        " (name, email, password_hash, code_hash, code_attempts, code_expires_at)"
        " VALUES (:name, :email, :password_hash, :code_hash, :code_attempts, now())"
    )
    await session.execute(insert, valid)

    with pytest.raises(IntegrityError, match=constraint):
        await session.execute(insert, {**valid, **values})


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"email_hash": b"person@example.com"}, "email_attempts_email_hash_check"),
        ({"attempts": 0}, "email_attempts_attempts_check"),
        ({}, "email_attempts_email_hash_key"),
    ],
)
async def test_database_refuses_a_wrong_count_of_emails(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    valid = {"email_hash": TOKEN_HASH, "attempts": 1, "resets_at": in_an_hour()}
    await add(session, EmailAttempts(**valid))

    with pytest.raises(IntegrityError, match=constraint):
        await add(session, EmailAttempts(**{**valid, **values}))


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"email": "person"}, "password_resets_email_check"),
        ({"code_hash": "123456"}, "password_resets_code_hash_check"),
        ({"code_attempts": -1}, "password_resets_code_attempts_check"),
    ],
)
async def test_database_refuses_a_wrong_password_reset(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    valid = {
        "email": "person@example.com",
        "code_hash": "$argon2id$invented",
        "code_attempts": 0,
    }
    # Plain SQL, because the model refuses a value that is not hashed before it is sent.
    insert = text(
        "INSERT INTO password_resets (email, code_hash, code_attempts, code_expires_at)"
        " VALUES (:email, :code_hash, :code_attempts, now())"
    )
    await session.execute(insert, valid)

    with pytest.raises(IntegrityError, match=constraint):
        await session.execute(insert, {**valid, **values})


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"email_hash": b"person@example.com"}, "password_reset_attempts_email_hash_check"),
        ({"attempts": 0}, "password_reset_attempts_attempts_check"),
        ({}, "password_reset_attempts_email_hash_key"),
    ],
)
async def test_database_refuses_a_wrong_count_of_reset_codes(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    valid = {"email_hash": TOKEN_HASH, "attempts": 1, "resets_at": in_an_hour()}
    await add(session, PasswordResetAttempts(**valid))

    with pytest.raises(IntegrityError, match=constraint):
        await add(session, PasswordResetAttempts(**{**valid, **values}))


async def test_external_account_opens_only_one_account(session: AsyncSession) -> None:
    linked = await make_external_account(session, await make_account(session))

    with pytest.raises(IntegrityError, match="external_accounts_provider_subject_key"):
        await make_external_account(session, await make_account(session), subject=linked.subject)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"provider": "invented"}, "external_accounts_provider_check"),
        ({"subject": ""}, "external_accounts_subject_check"),
    ],
)
async def test_database_refuses_a_wrong_external_account(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    account = await make_account(session)

    with pytest.raises(IntegrityError, match=constraint):
        await make_external_account(session, account, **values)


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"token_hash": b"short"}, "external_sign_ins_token_hash_check"),
        ({}, "external_sign_ins_token_hash_key"),
        ({"provider": "invented"}, "external_sign_ins_provider_check"),
        ({"subject": None}, "external_sign_ins_identity_check"),
        ({"is_answered": False}, "external_sign_ins_identity_check"),
        (
            {"subject": None, "name": None, "email": None, "is_email_confirmed": True},
            "external_sign_ins_is_email_confirmed_check",
        ),
        ({"subject": ""}, "external_sign_ins_subject_check"),
        ({"name": " "}, "external_sign_ins_name_check"),
        ({"email": "person"}, "external_sign_ins_email_check"),
        ({"code_hash": "123456"}, "external_sign_ins_code_hash_check"),
        ({"code_hash": None}, "external_sign_ins_code_check"),
        ({"code_attempts": -1}, "external_sign_ins_code_attempts_check"),
    ],
)
async def test_database_refuses_a_wrong_external_sign_in(
    session: AsyncSession, values: dict[str, Any], constraint: str
) -> None:
    valid = {
        "token_hash": TOKEN_HASH,
        "provider": "google",
        "is_answered": True,
        "subject": "invented",
        "name": "Invented Person",
        "email": "person@example.com",
        "is_email_confirmed": False,
        "code_hash": "$argon2id$invented",
        "code_attempts": 0,
    }
    # Plain SQL, because the model refuses a value that is not hashed before it is sent.
    insert = text(
        "INSERT INTO external_sign_ins"
        " (token_hash, provider, is_answered, subject, name, email, is_email_confirmed,"
        " code_hash, code_attempts, code_expires_at)"
        " VALUES (:token_hash, :provider, :is_answered, :subject, :name, :email,"
        " :is_email_confirmed, :code_hash, :code_attempts, now())"
    )
    await session.execute(insert, valid)

    with pytest.raises(IntegrityError, match=constraint):
        await session.execute(
            insert, {**valid, **({"token_hash": b"x" * 32} if values else {}), **values}
        )
