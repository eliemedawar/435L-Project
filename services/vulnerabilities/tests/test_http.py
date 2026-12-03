"""Real routing, authorization and failure paths. Developed by: Marc Bteich."""
import pytest
from common.testing import token_for
from common.config import Config
from common.app_factory import _register_fault_injection

# Developed by: Marc Bteich
@pytest.mark.parametrize('path', ['/vulnerabilities', '/vulnerabilities/999999'])
def test_requires_auth(client, path):
    assert client.get(path).status_code == 401

# Developed by: Marc Bteich
def test_wrong_role(client):
    response = client.post('/vulnerabilities', json={}, headers={'Authorization': 'Bearer '+token_for('user')})
    assert response.status_code == 403

# Developed by: Marc Bteich
def test_missing_and_overflow(client, headers):
    for record in (999999, 2**63):
        assert client.get(f'/vulnerabilities/{record}', headers=headers).status_code == 404

# Developed by: Marc Bteich
@pytest.mark.parametrize('body', [{}, {'unknown': 1}, [], None])
def test_bad_body(client, headers, body):
    response = client.post('/vulnerabilities', json=body, headers=headers)
    assert response.status_code == 400

# Developed by: Marc Bteich
def test_malformed_json(client, headers):
    assert client.post('/vulnerabilities', data='{', content_type='application/json', headers=headers).status_code == 400

# Developed by: Marc Bteich
def test_invalid_token(client):
    assert client.get('/vulnerabilities', headers={'Authorization': 'Bearer invalid'}).status_code == 401

# Developed by: Marc Bteich
def test_unexpected_error_is_generic(app, client):
    _register_fault_injection(app)
    response = client.get('/health', headers={'X-Fault-Inject': '500'})
    assert response.status_code == 500
    assert response.json == {'status': 'error', 'message': 'Internal server error'}

# Developed by: Marc Bteich
def test_readiness_outage(client, monkeypatch):
    from common import health
    monkeypatch.setattr(health, '_check_service', lambda name: {'status': 'down', 'error': 'not reachable'})
    response = client.get('/ready')
    assert response.status_code == 503
    assert response.json['checks']['users']['status'] == 'down'

# Developed by: Marc Bteich
@pytest.mark.parametrize('query', ['', '?unknown=x', '?severity=High&severity=Low'])
def test_bad_search(client, headers, query):
    assert client.get('/vulnerabilities/search'+query, headers=headers).status_code == 400
