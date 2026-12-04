"""Fixtures for the Playbooks (incident response workflow) service tests. Developed by: Zoulfikar Shokor.

Fresh temporary SQLite database per test. Playbooks calls two other services:
  - Users   GET /internal/users/<id>  (verify an assigned user)   -> answered by recorder.responses
  - Logs    POST /logs                (audit + history archiving) -> recorded by recorder.logs
"""
import pytest

from common.testing import add_user, make_test_app, stub_clients
from services.playbooks.routes import playbooks_bp
from services.playbooks.routes_recommendations import recommendations_bp


# Developed by: Zoulfikar Shokor
@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """Passwords are never checked here: hash test accounts at bcrypt's minimum cost."""
    import bcrypt
    real_gensalt = bcrypt.gensalt
    monkeypatch.setattr(bcrypt, "gensalt", lambda rounds=4, prefix=b"2b": real_gensalt(4, prefix))


# Developed by: Zoulfikar Shokor
@pytest.fixture
def recorder(monkeypatch):
    return stub_clients(monkeypatch, "services.playbooks.service", "services.playbooks.recommendations")


# Developed by: Zoulfikar Shokor
@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app("playbooks", playbooks_bp, recommendations_bp, tmp_path=tmp_path)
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
@pytest.fixture
def people(app, recorder):
    """Real users (playbooks.created_by is a foreign key). The Users-service stub knows each of them;
    'sami' is a suspended analyst, so assigning him must be refused."""
    found = {name: add_user(name, role=role, status=status) for name, role, status in
             (("admin", "admin", "Active"), ("lara", "analyst", "Active"), ("audrey", "auditor", "Active"),
              ("rami", "user", "Active"), ("sami", "analyst", "Suspended"))}
    for user in found.values():
        recorder.responses[("users", f"/internal/users/{user.id}")] = (200, {
            "id": user.id, "username": user.username, "role": user.role, "account_status": user.account_status})
    return found


# Developed by: Zoulfikar Shokor
def actor(user):
    return {"user_id": user.id, "username": user.username, "role": user.role}


# Developed by: Zoulfikar Shokor
@pytest.fixture
def playbook_body():
    return {"name": "Ransomware containment", "description": "Isolate, preserve evidence, restore",
            "incident_category": "Malware", "severity": "Critical"}
