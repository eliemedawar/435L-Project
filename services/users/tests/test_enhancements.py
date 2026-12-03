"""Tests for the Sprint II enhancements of the Users service: rate limiting and MFA (TOTP).
Developed by: Elie Medawar."""
import jwt
import pyotp
import pytest
from sqlalchemy import create_engine, inspect, text

from common import ratelimit
from common.config import Config
from common.testing import auth_header, token_for
from models.users import ensure_columns
from services.users.tests.conftest import ADMIN_PASSWORD, USER_PASSWORD


def login(client, username, password, otp=None):
    body = {"username": username, "password": password}
    if otp is not None:
        body["otp"] = otp
    return client.post("/users/login", json=body)


# ---------------------------------------------------------------- rate limiting
class TestRateLimiter:
    def test_sliding_window(self):
        for second in range(5):
            assert ratelimit.check("demo", "k", 5, 60, now=100 + second) == 0      # 5 allowed
        wait = ratelimit.check("demo", "k", 5, 60, now=105)
        assert 50 <= wait <= 60                                                   # 6th refused
        assert ratelimit.check("demo", "k", 5, 60, now=161) == 0                  # oldest left the window

    def test_keys_are_counted_separately(self):
        for _ in range(5):
            ratelimit.check("demo", "a", 5, 60, now=1)
        assert ratelimit.check("demo", "b", 5, 60, now=1) == 0

    @pytest.mark.parametrize("value", ["0/60", "5/0", "five/60", "5"])
    def test_invalid_limits(self, value):
        with pytest.raises(ValueError):
            ratelimit.parse_limit(value)


class TestRateLimitedEndpoints:
    def test_sixth_login_attempt_in_a_minute_gets_429(self, client, employee, recorder):
        for _ in range(5):
            assert login(client, "rami", "Wrong!Passw0rd").status_code == 401
        blocked = login(client, "rami", USER_PASSWORD)          # even the right password waits
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) > 0
        assert "Too many login attempts" in blocked.get_json()["message"]
        assert "RATE_LIMITED" in recorder.actions()

    def test_limit_is_per_account(self, client, employee, admin):
        for _ in range(5):
            login(client, "rami", "Wrong!Passw0rd")
        assert login(client, "admin", ADMIN_PASSWORD).status_code == 200

    def test_limit_is_configurable(self, client, employee, monkeypatch):
        monkeypatch.setenv("RATE_LIMIT_LOGIN", "2/60")
        assert [login(client, "rami", USER_PASSWORD).status_code for _ in range(3)] == [200, 200, 429]

    def test_limits_can_be_switched_off(self, client, employee, monkeypatch):
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "0")
        assert all(login(client, "rami", "Wrong!Passw0rd").status_code == 401 for _ in range(8))

    def test_registration_is_throttled_per_client(self, client, register_body, monkeypatch):
        monkeypatch.setenv("RATE_LIMIT_REGISTER", "2/3600")
        codes = [client.post("/users/register", json={**register_body, "username": f"new{n}",
                                                      "email": f"new{n}@corp.test"}).status_code for n in range(3)]
        assert codes == [201, 201, 429]


# ---------------------------------------------------------------- MFA
@pytest.fixture
def enrolled(client, admin):
    """Admin with MFA enabled; returns the TOTP generator of their authenticator app."""
    headers = auth_header("admin", admin.id, "admin")
    secret = client.post("/users/mfa/setup", headers=headers).get_json()["data"]["secret"]
    totp = pyotp.TOTP(secret)
    assert client.post("/users/mfa/verify", json={"otp": totp.now()}, headers=headers).status_code == 200
    return totp


class TestMfa:
    def test_setup_returns_a_secret_and_an_authenticator_uri(self, client, admin):
        data = client.post("/users/mfa/setup", headers=auth_header("admin", admin.id, "admin")).get_json()["data"]
        assert len(data["secret"]) == 32
        assert data["otpauth_uri"].startswith("otpauth://totp/SIDRMS:")
        assert admin.mfa_enabled is False                    # not active until a code is verified

    def test_wrong_enrollment_code_is_rejected(self, client, admin):
        headers = auth_header("admin", admin.id, "admin")
        client.post("/users/mfa/setup", headers=headers)
        response = client.post("/users/mfa/verify", json={"otp": "000000"}, headers=headers)
        assert response.status_code == 400 and admin.mfa_enabled is False

    @pytest.mark.parametrize("otp", ["12345", "abcdef", "1234567", 123456])
    def test_malformed_codes(self, client, admin, otp):
        headers = auth_header("admin", admin.id, "admin")
        client.post("/users/mfa/setup", headers=headers)
        assert client.post("/users/mfa/verify", json={"otp": otp}, headers=headers).status_code == 400

    def test_login_needs_the_code_once_enabled(self, client, enrolled, recorder):
        missing = login(client, "admin", ADMIN_PASSWORD)
        assert missing.status_code == 401 and "code required" in missing.get_json()["message"]
        wrong = login(client, "admin", ADMIN_PASSWORD, otp="000000")
        assert wrong.status_code == 401
        assert "MFA_FAILED" in recorder.actions()

    def test_password_and_code_give_an_mfa_token(self, client, enrolled):
        response = login(client, "admin", ADMIN_PASSWORD, otp=enrolled.now())
        assert response.status_code == 200
        claims = jwt.decode(response.get_json()["data"]["token"], Config.JWT_SECRET, algorithms=["HS256"])
        assert claims["mfa"] is True

    def test_wrong_password_never_reaches_the_code_check(self, client, enrolled):
        assert login(client, "admin", "Wrong!Passw0rd", otp=enrolled.now()).status_code == 401

    def test_setup_twice_is_a_conflict(self, client, admin, enrolled):
        assert client.post("/users/mfa/setup", headers=auth_header("admin", admin.id, "admin")).status_code == 409

    def test_disable_needs_a_valid_code(self, client, admin, enrolled):
        headers = auth_header("admin", admin.id, "admin")
        assert client.post("/users/mfa/disable", json={"otp": "000000"}, headers=headers).status_code == 401
        assert client.post("/users/mfa/disable", json={"otp": enrolled.now()}, headers=headers).status_code == 200
        assert login(client, "admin", ADMIN_PASSWORD).status_code == 200


class TestMfaEnforcement:
    def test_delete_needs_an_mfa_admin_session(self, client, admin, employee, recorder):
        plain = {"Authorization": f"Bearer {token_for('admin', admin.id, 'admin')}"}
        blocked = client.delete(f"/users/{employee.id}", headers=plain)
        assert blocked.status_code == 403 and "multi-factor" in blocked.get_json()["message"]
        assert "MFA_ENFORCEMENT_BLOCKED" in recorder.actions()

    def test_role_change_needs_mfa_but_profile_edits_do_not(self, client, admin, employee):
        plain = auth_header("admin", admin.id, "admin")
        assert client.put(f"/users/{employee.id}", json={"role": "auditor"}, headers=plain).status_code == 403
        assert client.put(f"/users/{employee.id}", json={"department": "HR"}, headers=plain).status_code == 200

    def test_mfa_login_allows_the_sensitive_operation(self, client, enrolled, employee):
        token = login(client, "admin", ADMIN_PASSWORD, otp=enrolled.now()).get_json()["data"]["token"]
        assert client.delete(f"/users/{employee.id}",
                             headers={"Authorization": f"Bearer {token}"}).status_code == 200

    def test_enforcement_can_be_switched_off(self, client, admin, employee, monkeypatch):
        monkeypatch.setattr(Config, "MFA_ENFORCE_ADMIN", False)
        assert client.delete(f"/users/{employee.id}", headers=auth_header("admin", admin.id)).status_code == 200


def test_migration_adds_mfa_columns_to_an_old_database(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(30))"))
        connection.execute(text("INSERT INTO users (username) VALUES ('legacy')"))
    ensure_columns(engine)
    ensure_columns(engine)                                   # idempotent
    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    assert {"mfa_secret", "mfa_enabled"} <= columns
    with engine.connect() as connection:
        assert connection.execute(text("SELECT mfa_enabled FROM users")).scalar() == 0
    engine.dispose()
