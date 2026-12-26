import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from sample_hub_api.shared.auth import passwords
from sample_hub_api.shared.auth.passwords import (
    PasswordWeakness,
    check_password,
    find_password_weakness,
    hash_password,
)

PASSWORD = "invented-password"


def test_hash_matches_only_its_password() -> None:
    password_hash = hash_password(PASSWORD)

    assert PASSWORD not in password_hash
    assert PasswordHasher().verify(password_hash, PASSWORD)
    with pytest.raises(VerifyMismatchError):
        PasswordHasher().verify(password_hash, "another-password")


def test_password_matches_however_the_device_encodes_its_letters() -> None:
    one_character, two_characters = "caf\u00e9", "cafe\u0301"

    assert PasswordHasher().verify(hash_password(two_characters), one_character)


async def test_check_accepts_only_the_right_password() -> None:
    password_hash = hash_password("cafe\u0301")

    assert await check_password("caf\u00e9", password_hash)
    assert not await check_password("another-password", password_hash)


async def test_missing_hash_costs_as_much_as_a_wrong_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hashed: list[str] = []
    monkeypatch.setattr(passwords, "hash_password", hashed.append)

    assert not await check_password(PASSWORD, None)

    assert hashed == [PASSWORD]


def test_equal_passwords_get_different_hashes() -> None:
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


@pytest.mark.parametrize(
    "password",
    [
        "1qaz2wsx3edc4rfv",
        "maytheforcebewithyou",
        "MayTheForceBeWithYou",
        "may the force be with you",
    ],
)
def test_password_on_the_list_is_well_known_in_any_spelling(password: str) -> None:
    assert find_password_weakness(password, email=None) is PasswordWeakness.WELL_KNOWN


@pytest.mark.parametrize(
    "password",
    [
        PASSWORD,
        "an invented phrase about crystals",
        # On the list only without the spaces, and too short then to say anything about this one.
        "p a s s w o r d",
        "~" + "invented" * 127,
    ],
)
def test_other_passwords_are_accepted(password: str) -> None:
    assert find_password_weakness(password, email=None) is None
