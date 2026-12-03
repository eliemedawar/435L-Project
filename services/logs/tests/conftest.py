"""Fixtures for the Audit Logging service tests. Developed by: Elie Medawar."""
import pytest

from common.testing import add_user, make_test_app, stub_clients
from services.logs.routes import logs_bp


@pytest.fixture
def recorder(monkeypatch):
    return stub_clients(monkeypatch, "services.logs.service")


@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app("logs", logs_bp, tmp_path=tmp_path)
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def users(app):
    """An admin and a regular user who appear in the audit records."""
    return {"admin": add_user("admin", role="admin"), "rami": add_user("rami")}


@pytest.fixture
def admin_actor(users):
    admin = users["admin"]
    return {"user_id": admin.id, "username": admin.username, "role": "admin"}


@pytest.fixture
def log_body(users):
    return {"user_id": users["rami"].id, "action": "account_review", "description": "Quarterly review",
            "severity": "Information", "related_service": "users"}
