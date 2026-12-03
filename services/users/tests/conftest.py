"""Fixtures for the Users service tests. Developed by: Elie Medawar."""
import pytest

from common.testing import add_user, make_test_app, stub_clients
from services.users.routes import users_bp

ADMIN_PASSWORD = "Adm1n!Passw0rd"
USER_PASSWORD = "Us3r!Passw0rd"


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Rate-limit counters live in memory: start every test from zero."""
    from common import ratelimit
    ratelimit.reset()
    yield
    ratelimit.reset()


@pytest.fixture
def recorder(monkeypatch):
    """Audit logs are recorded in memory instead of being sent to the Logs service."""
    return stub_clients(monkeypatch, "services.users.service", "services.users.routes")


@pytest.fixture
def app(tmp_path, recorder):
    """A Users app on an empty temporary database (never database/sidrms.db)."""
    app = make_test_app("users", users_bp, tmp_path=tmp_path)
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(app):
    return add_user("admin", role="admin", password=ADMIN_PASSWORD)


@pytest.fixture
def employee(app):
    return add_user("rami", role="user", password=USER_PASSWORD, email="rami@corp.test")


@pytest.fixture
def register_body():
    return {"full_name": "Nadia Saab", "username": "nadia", "email": "nadia@corp.test",
            "password": USER_PASSWORD, "department": "Compliance"}
