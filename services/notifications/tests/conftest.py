"""Fixtures for the Notification and Alert Management service tests. Developed by: Zoulfikar Shokor.

Every test runs on a fresh temporary SQLite database (common.testing.make_test_app), never on
database/sidrms.db. Audit-log calls to the Logs service are recorded in memory by stub_clients.
"""
import pytest

from common.testing import add_user, make_test_app, stub_clients
from services.notifications.routes import notifications_bp
from services.notifications.routes_delivery import deliveries_bp


# Developed by: Zoulfikar Shokor
@pytest.fixture(autouse=True)
def no_real_email(monkeypatch):
    """Tests never reach a real SMTP server: provider settings from a developer's .env are cleared (so the
    e-mail channel is 'not configured') and any connection attempt fails loudly unless a test installs
    the FakeSMTP from test_delivery.py."""
    for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_STARTTLS", "SMTP_FROM",
                 "SMTP_TIMEOUT", "EMAIL_ALERT_MIN_SEVERITY"):
        monkeypatch.delenv(name, raising=False)

    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to open a real SMTP connection")
    monkeypatch.setattr("services.notifications.provider.EmailProvider.smtp_class", refuse)


# Developed by: Zoulfikar Shokor
@pytest.fixture
def recorder(monkeypatch):
    """Audit logs (log_event) are recorded instead of being sent to the Logs service."""
    return stub_clients(monkeypatch, "services.notifications.service", "services.notifications.delivery")


# Developed by: Zoulfikar Shokor
@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app("notifications", notifications_bp, deliveries_bp, tmp_path=tmp_path)
    with app.app_context():
        yield app
        from common.db import db
        db.session.remove()
        db.engine.dispose()        # close the temporary database's connections (no ResourceWarning)


# Developed by: Zoulfikar Shokor
@pytest.fixture
def client(app):
    return app.test_client()


# Developed by: Zoulfikar Shokor
@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """These tests never check passwords: hash test accounts at bcrypt's minimum cost (4) instead of 12."""
    import bcrypt
    real_gensalt = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=4, prefix=b"2b": real_gensalt(4, prefix))


# Developed by: Zoulfikar Shokor
@pytest.fixture
def people(app):
    """Real users (notifications have a foreign key to users.id), by name; 'auditor' is an alias of audrey."""
    found = {name: add_user(name, role=role) for name, role in
             (("admin", "admin"), ("lara", "analyst"), ("rami", "user"), ("audrey", "auditor"), ("maya", "user"))}
    found["auditor"] = found["audrey"]
    return found


# Developed by: Zoulfikar Shokor
def actor(user):
    """The g.user dictionary the routes pass to the service layer."""
    return {"user_id": user.id, "username": user.username, "role": user.role}


# Developed by: Zoulfikar Shokor
@pytest.fixture
def body(people):
    return {"user_id": people["rami"].id, "title": "Incident #4 assigned", "message": "Please investigate",
            "notification_type": "Incident Assignment", "severity": "High"}
