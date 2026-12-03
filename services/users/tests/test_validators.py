"""Unit tests for the Users validation rules. Developed by: Elie Medawar."""
import pytest

from common.errors import ValidationError
from services.users.service import PasswordValidator, UserValidator


class TestPasswordValidator:
    def test_strong_password_is_accepted(self):
        PasswordValidator.validate("Str0ng!Passw0rd")   # no exception

    @pytest.mark.parametrize("password, missing", [
        ("alllowercase1!", "an uppercase letter"),
        ("ALLUPPERCASE1!", "a lowercase letter"),
        ("NoDigitsHere!", "a digit"),
        ("NoSymbols123", "a special character"),
    ])
    def test_each_missing_rule_is_reported(self, password, missing):
        with pytest.raises(ValidationError, match=missing):
            PasswordValidator.validate(password)

    def test_boundary_lengths(self):
        PasswordValidator.validate("Aa1!" + "x" * 4)      # exactly 8: accepted
        PasswordValidator.validate("Aa1!" + "x" * 60)     # exactly 64: accepted
        with pytest.raises(ValidationError, match="8-64 characters"):
            PasswordValidator.validate("Aa1!xxx")          # 7
        with pytest.raises(ValidationError, match="8-64 characters"):
            PasswordValidator.validate("Aa1!" + "x" * 61)  # 65

    def test_non_string_password_is_rejected(self):
        with pytest.raises(ValidationError, match="must be a string"):
            PasswordValidator.validate(12345678)


class TestUsernameValidator:
    @pytest.mark.parametrize("name", ["abc", "a" * 30, "rami.h", "lara_k", "  padded  "])
    def test_valid_usernames(self, name):
        assert UserValidator.username(name) == name.strip()

    @pytest.mark.parametrize("name", ["ab", "a" * 31, "has space", "semi;colon", "a' OR '1'='1", "", None, 42])
    def test_invalid_usernames(self, name):
        with pytest.raises(ValidationError, match="Username must be 3-30 characters"):
            UserValidator.username(name)
