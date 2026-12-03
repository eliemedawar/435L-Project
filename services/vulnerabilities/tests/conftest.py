"""Isolated fixtures. Developed by: Marc Bteich."""
import pytest
from common.testing import make_test_app, stub_clients, token_for, add_user
from services.vulnerabilities.routes import vulnerabilities_bp

# Developed by: Marc Bteich
@pytest.fixture
def recorder(monkeypatch):
    return stub_clients(monkeypatch, 'services.vulnerabilities.service')

# Developed by: Marc Bteich
@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app('vulnerabilities', vulnerabilities_bp, tmp_path=tmp_path, dependencies=('users',))
    with app.app_context():
        add_user('fixture_owner', role='admin')
        from common.db import db
        from models.assets import Asset
        db.session.add(Asset(asset_name='Fixture', asset_type='Server', ip_address='192.0.2.1',
                             owner_id=1, department='IT', criticality='High', status='Active'))
        db.session.commit()
        recorder.responses[('users', '/internal/users/1')] = (200, {'id': 1})
        recorder.responses[('users', '/internal/users')] = (200, [{'id': 1}])
        recorder.responses[('assets', '/internal/assets/1')] = (200, {'id': 1})
        yield app
        db.session.remove()
        db.engine.dispose()

# Developed by: Marc Bteich
@pytest.fixture
def client(app):
    return app.test_client()

# Developed by: Marc Bteich
@pytest.fixture
def headers():
    return {'Authorization': f'Bearer {token_for("admin")}'}
