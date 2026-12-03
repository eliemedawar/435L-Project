"""Shared pytest helpers for every service (Sprint II). Owner: Elie Medawar.

Tests never touch database/sidrms.db or other services:
- each test gets a fresh temporary SQLite database (make_test_app),
- calls to other services are replaced by an in-memory recorder (stub_clients).

Typical conftest.py:

    import pytest
    from common.testing import make_test_app, stub_clients, token_for
    from services.users.routes import users_bp

    @pytest.fixture
    def app(tmp_path, monkeypatch):
        stub_clients(monkeypatch, "services.users.service")
        return make_test_app("users", users_bp, tmp_path=tmp_path)

    @pytest.fixture
    def client(app):
        return app.test_client()
"""
import importlib
import os

# Test secrets are set before common.config is imported, so tests never depend on a real .env.
os.environ.setdefault("JWT_SECRET", "pytest-jwt-secret-not-for-production")
os.environ.setdefault("SERVICE_KEY", "pytest-service-key-not-for-production")


def make_test_app(service_name, *blueprints, tmp_path, dependencies=()):
    """A service app bound to an empty temporary database. Returns the Flask app (TESTING=True)."""
    from common.config import Config
    from common.app_factory import create_service_app

    Config.DATABASE_URL = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    app = create_service_app(service_name, *blueprints, dependencies=dependencies)
    app.config["TESTING"] = True
    return app


def token_for(role, user_id=1, username=None):
    """A valid JWT for a user with this role (the user does not have to exist for role checks)."""
    from common.auth import create_token
    return create_token(user_id, username or f"{role}{user_id}", role)


def auth_header(role, user_id=1, username=None):
    return {"Authorization": f"Bearer {token_for(role, user_id, username)}"}


def service_header():
    from common.config import Config
    return {"X-Service-Key": Config.SERVICE_KEY}


class ClientRecorder:
    """Stands in for common.clients: records audit logs and notifications instead of sending them,
    and answers fetch_service/get_service from a dict you fill in a test."""

    def __init__(self):
        self.logs = []
        self.notifications = []
        self.responses = {}          # (service, path) -> (status_code, data); missing = service down

    def log_event(self, user_id, action, description, severity="Information", service=None):
        self.logs.append(dict(user_id=user_id, action=action, description=description, severity=severity))
        return True

    def send_notification(self, user_id, title, message, ntype, severity):
        self.notifications.append(dict(user_id=user_id, title=title, type=ntype, severity=severity))
        return True

    def fetch_service(self, service_name, path, params=None):
        return self.responses.get((service_name, path), (None, None))

    def get_service(self, service_name, path, params=None):
        status, data = self.fetch_service(service_name, path, params)
        return data if status == 200 else None

    def actions(self):
        return [entry["action"] for entry in self.logs]


def stub_clients(monkeypatch, *module_names):
    """Replace the service-to-service helpers everywhere they were imported. Returns the recorder."""
    recorder = ClientRecorder()
    for name in ("common.clients", "common.auth") + module_names:
        module = importlib.import_module(name)
        for helper in ("log_event", "send_notification", "fetch_service", "get_service"):
            if hasattr(module, helper):
                monkeypatch.setattr(module, helper, getattr(recorder, helper))
    return recorder


def add_user(username, role="user", password="Str0ng!Passw0rd", status="Active", **fields):
    """Insert a user directly (call inside app.app_context()). Returns the User."""
    from common.db import db
    from models.users import User
    user = User(full_name=fields.get("full_name", username.title()), username=username,
                email=fields.get("email", f"{username}@corp.test"), department=fields.get("department", "IT"),
                role=role, account_status=status)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user
