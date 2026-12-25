import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from sample_hub_api.shared.auth.passwords import hash_password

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


def test_equal_passwords_get_different_hashes() -> None:
    assert hash_password(PASSWORD) != hash_password(PASSWORD)
