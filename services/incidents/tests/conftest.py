"""Fixtures for the Incident Management service tests. Developed by: Elie Medawar.

The Assets and Users services are not called: the recorder from common.testing answers
fetch_service() with the responses each test sets up.
"""
import pytest

from common.db import db
from models.assets import Asset
from common.testing import add_user, make_test_app, stub_clients
from services.incidents.routes import incidents_bp


@pytest.fixture
def recorder(monkeypatch):
    return stub_clients(monkeypatch, "services.incidents.service")


@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app("incidents", incidents_bp, tmp_path=tmp_path)
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def people(app, recorder):
    """Reporter, analysts and admin; the Users service stub knows each of them."""
    found = {name: add_user(name, role=role) for name, role in
             (("admin", "admin"), ("rami", "user"), ("maya", "user"), ("lara", "analyst"), ("omar", "analyst"))}
    for user in found.values():
        recorder.responses[("users", f"/internal/users/{user.id}")] = (200, {
            "id": user.id, "username": user.username, "role": user.role, "account_status": "Active"})
    # Real asset rows (Marc's model) so the incidents.asset_id foreign key is satisfied.
    for number in (1, 2):
        db.session.add(Asset(asset_name=f"Server {number}", asset_type="Server", ip_address=f"10.0.0.{number}",
                             owner_id=found["admin"].id, department="IT", criticality="High"))
    db.session.commit()
    recorder.responses[("assets", "/internal/assets/1")] = (200, {"id": 1})
    recorder.responses[("assets", "/internal/assets/2")] = (200, {"id": 2})
    return found


def actor(user):
    return {"user_id": user.id, "username": user.username, "role": user.role}


@pytest.fixture
def incident_body():
    return {"title": "Phishing email", "description": "Employee clicked a link", "category": "Phishing",
            "severity": "Medium", "asset_id": 1}
