"""Validation boundaries and asset rules. Developed by: Marc Bteich."""
import pytest
from werkzeug.datastructures import MultiDict
from common.db import db
from common.errors import ValidationError, NotFoundError
from services.assets.service import AssetService, AssetValidator, UsersUnavailable

ACTOR = {'user_id': 1}
BODY = dict(asset_name='Edge server', asset_type='Server', ip_address='2001:db8::1',
            owner_id=1, department='SOC', criticality='High')


# Developed by: Marc Bteich
@pytest.mark.parametrize('value', ['127.0.0.1', '2001:db8::1'])
def test_ip_valid(value):
    assert AssetValidator.ip(value) == value


# Developed by: Marc Bteich
@pytest.mark.parametrize('value', ['', '999.1.1.1', 'fe80::1%eth0', None, 12])
def test_ip_invalid(value):
    with pytest.raises(ValidationError):
        AssetValidator.ip(value)


# Developed by: Marc Bteich
@pytest.mark.parametrize('value', [True, 0, -1, 2**63, '1'])
def test_owner_invalid(value):
    with pytest.raises(ValidationError):
        AssetValidator.validate(dict(BODY, owner_id=value))


# Developed by: Marc Bteich
def test_string_boundary_and_defaults():
    assert AssetValidator.validate(dict(BODY, asset_name='a'*150))['status'] == 'Active'
    assert AssetValidator.validate(dict(BODY, owner_id=2**63-1))['owner_id'] == 2**63-1
    for field, value in [('asset_name', 'a'*151), ('department', ' '), ('criticality', 'Extreme')]:
        with pytest.raises(ValidationError):
            AssetValidator.validate(dict(BODY, **{field: value}))


# Developed by: Marc Bteich
def test_owner_missing_or_down(app, recorder):
    recorder.responses[('users', '/internal/users/1')] = (404, None)
    with pytest.raises(ValidationError):
        AssetService.create(BODY, ACTOR)
    recorder.responses.clear()
    with pytest.raises(UsersUnavailable):
        AssetService.create(BODY, ACTOR)


# Developed by: Marc Bteich
def test_crud_and_audit(app, recorder):
    item = AssetService.create(BODY, ACTOR)
    key = item.id
    assert AssetService.get(key).asset_name == BODY['asset_name']
    assert AssetService.update(key, {'department': 'Ops'}, ACTOR).department == 'Ops'
    assert len(AssetService.search(MultiDict({"ip": BODY['ip_address']}))) == 1
    AssetService.delete(key, ACTOR)
    with pytest.raises(NotFoundError):
        AssetService.get(key)
    assert recorder.actions() == ['ASSET_CREATED', 'ASSET_UPDATED', 'ASSET_DELETED']


# Developed by: Marc Bteich
@pytest.mark.parametrize('params', [MultiDict({"type": 'Server'}), MultiDict({"criticality": 'High'}),
                                 MultiDict({"department": 'IT'}), MultiDict({"name": 'Fixture'})])
def test_search(app, params):
    assert len(AssetService.search(params)) == 1


# Developed by: Marc Bteich
def test_literal_wildcard(app):
    assert AssetService.search(MultiDict({"name": '%'})) == []
    assert AssetService.search(MultiDict({"name": '_'})) == []


# Developed by: Marc Bteich
def test_stats_and_empty(app):
    result = AssetService.stats()
    assert result['total_assets'] == 1
    assert result['by_type']['Server'] == 1
    assert result['critical_assets'] == 0
    AssetService.create(dict(BODY, criticality='Critical', asset_type='Database'), ACTOR)
    result = AssetService.stats()
    assert result['total_assets'] == 2
    assert result['critical_assets'] == 1
    assert result['by_type']['Database'] == 1
    from models.assets import Asset
    Asset.query.delete()
    db.session.commit()
    assert AssetService.stats()['total_assets'] == 0


# Developed by: Marc Bteich
def test_http_success_and_dependency_failure(client, headers, recorder):
    response = client.post('/assets', json=BODY, headers=headers)
    assert response.status_code == 201
    key = response.json['data']['id']
    assert client.get(f'/assets/{key}', headers=headers).status_code == 200
    assert client.put(f'/assets/{key}', json={'status': 'Inactive'}, headers=headers).status_code == 200
    assert client.delete(f'/assets/{key}', headers=headers).status_code == 200
    recorder.responses.clear()
    assert client.post('/assets', json=BODY, headers=headers).status_code == 503
