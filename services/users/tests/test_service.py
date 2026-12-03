"""Unit tests for UserService business rules. Developed by: Elie Medawar."""
import jwt
import pytest

from common.config import Config
from common.errors import AuthError, ConflictError, ForbiddenError, NotFoundError, ValidationError
from models.users import User
from services.users.service import UserService
from services.users.tests.conftest import ADMIN_PASSWORD, USER_PASSWORD


def actor(user):
    return {"user_id": user.id, "username": user.username, "role": user.role}


class TestRegister:
    def test_self_registration_creates_a_regular_user_with_hashed_password(self, app, register_body, recorder):
        user = UserService.register(register_body)
        assert user.role == "user" and user.account_status == "Active"
        assert user.password_hash.startswith("$2b$") and USER_PASSWORD not in user.password_hash
        assert recorder.actions() == ["USER_CREATED"]

    def test_self_registration_cannot_request_a_privileged_role(self, app, register_body, recorder):
        with pytest.raises(ForbiddenError):
            UserService.register({**register_body, "role": "admin"})
        assert recorder.actions() == ["UNAUTHORIZED_ACCESS"]
        assert User.query.count() == 0

    def test_admin_can_create_an_analyst(self, app, admin, register_body):
        user = UserService.register({**register_body, "role": "analyst"}, actor=actor(admin))
        assert user.role == "analyst"

    def test_duplicate_username_is_case_insensitive(self, app, employee, register_body):
        with pytest.raises(ConflictError, match="already exists"):
            UserService.register({**register_body, "username": "RAMI"})

    def test_duplicate_email(self, app, employee, register_body):
        with pytest.raises(ConflictError, match="already registered"):
            UserService.register({**register_body, "email": "rami@corp.test"})

    def test_unknown_field_is_rejected(self, app, register_body):
        with pytest.raises(ValidationError, match="Unexpected field"):
            UserService.register({**register_body, "is_admin": True})

    def test_missing_fields_are_listed(self, app):
        with pytest.raises(ValidationError, match="full_name, email, password, department"):
            UserService.register({"username": "someone"})


class TestLogin:
    def test_success_returns_a_signed_token_and_updates_last_login(self, app, employee, recorder):
        token, user = UserService.login({"username": "rami", "password": USER_PASSWORD})
        claims = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
        assert claims["user_id"] == employee.id and claims["role"] == "user"
        assert user.last_login is not None
        assert recorder.actions() == ["LOGIN_SUCCESS"]

    def test_login_by_email(self, app, employee):
        _, user = UserService.login({"email": "RAMI@corp.test", "password": USER_PASSWORD})
        assert user.id == employee.id

    @pytest.mark.parametrize("body", [{"username": "rami", "password": "Wrong!Passw0rd"},
                                      {"username": "nobody", "password": USER_PASSWORD}])
    def test_wrong_credentials_give_the_same_error(self, app, employee, recorder, body):
        with pytest.raises(AuthError, match="Invalid username/email or password"):
            UserService.login(body)
        assert recorder.actions() == ["LOGIN_FAILED"]

    @pytest.mark.parametrize("status", ["Inactive", "Suspended"])
    def test_blocked_accounts_cannot_log_in(self, app, employee, recorder, status):
        employee.account_status = status
        with pytest.raises(ForbiddenError, match=status):
            UserService.login({"username": "rami", "password": USER_PASSWORD})
        assert recorder.actions() == ["LOGIN_BLOCKED"]

    def test_missing_password(self, app):
        with pytest.raises(ValidationError):
            UserService.login({"username": "rami"})


class TestUpdateAndDelete:
    def test_user_updates_own_department(self, app, employee):
        user = UserService.update(employee.id, {"department": "Accounting"}, actor(employee))
        assert user.department == "Accounting"

    def test_user_cannot_update_someone_else(self, app, admin, employee):
        with pytest.raises(ForbiddenError):
            UserService.update(admin.id, {"department": "X"}, actor(employee))

    def test_user_cannot_change_own_role(self, app, employee):
        with pytest.raises(ForbiddenError, match="roles or account status"):
            UserService.update(employee.id, {"role": "admin"}, actor(employee))

    def test_admin_role_change_is_audited(self, app, admin, employee, recorder):
        UserService.update(employee.id, {"role": "auditor"}, actor(admin))
        assert "ROLE_CHANGED" in recorder.actions()

    def test_invalid_role_value(self, app, admin, employee):
        with pytest.raises(ValidationError, match="Invalid role"):
            UserService.update(employee.id, {"role": "superuser"}, actor(admin))

    def test_update_missing_user(self, app, admin):
        with pytest.raises(NotFoundError):
            UserService.update(999, {"department": "X"}, actor(admin))

    def test_admin_cannot_delete_self(self, app, admin):
        with pytest.raises(ValidationError, match="own account"):
            UserService.delete(admin.id, actor(admin))

    def test_delete_then_not_found(self, app, admin, employee):
        UserService.delete(employee.id, actor(admin))
        with pytest.raises(NotFoundError):
            UserService.get_by_id(employee.id)


class TestQueries:
    def test_regular_user_sees_only_self(self, app, admin, employee):
        with pytest.raises(ForbiddenError):
            UserService.get_by_username("admin", actor(employee))
        assert UserService.get_by_username("RAMI", actor(employee)).id == employee.id

    def test_stats_counts_by_role_and_status(self, app, admin, employee):
        stats = UserService.stats()
        assert stats["total_users"] == 2
        assert stats["by_role"]["admin"] == 1 and stats["by_role"]["user"] == 1 and stats["by_role"]["auditor"] == 0
        assert stats["by_status"]["Active"] == 2
