"""CVSS boundaries, dependencies and ordered remediation. Developed by: Marc Bteich."""
import pytest
from werkzeug.datastructures import MultiDict
from common.db import db
from common.errors import APIError, ValidationError, NotFoundError
from services.vulnerabilities.service import VulnerabilityService, VulnerabilityValidator

BODY = dict(title='Test finding', description='Test description', cve_id='CVE-2026-1234',
            cvss_score=7.5, severity='High', asset_id=1, discovery_source='Lab scanner')
ACTOR = {'user_id': 1}


# Developed by: Marc Bteich
@pytest.mark.parametrize('score', [0, 0.1, 7.5, 10])
def test_cvss_boundaries(score):
    assert VulnerabilityValidator.score(score) == score


# Developed by: Marc Bteich
@pytest.mark.parametrize('score', [-0.1, 10.1, 5.55, True, '7.5', None, float('nan'), float('inf')])
def test_invalid_cvss(score):
    with pytest.raises(ValidationError):
        VulnerabilityValidator.score(score)


# Developed by: Marc Bteich
@pytest.mark.parametrize('value', ['cve-2026-1234', 'CVE-26-1234', 'CVE-2026-123', None, 'CVE-2026-'+'1'*32])
def test_invalid_cve(value):
    with pytest.raises(ValidationError):
        VulnerabilityValidator.cve(value)


# Developed by: Marc Bteich
def test_validation_bounds():
    assert VulnerabilityValidator.cve('CVE-2026-1234567') == 'CVE-2026-1234567'
    assert len(VulnerabilityValidator.validate(dict(BODY, title='x'*150))['title']) == 150
    for delta in ({'asset_id':True}, {'asset_id':0}, {'asset_id':2**63}, {'title':'x'*151}, {'status':'Open'}, {'severity':'Unknown'}):
        with pytest.raises(ValidationError):
            VulnerabilityValidator.validate(dict(BODY, **delta))


# Developed by: Marc Bteich
def test_dependency_failures(app, recorder):
    recorder.responses[('assets','/internal/assets/1')] = (404,None)
    with pytest.raises(ValidationError):
        VulnerabilityService.create(BODY, ACTOR)
    recorder.responses.clear()
    with pytest.raises(APIError) as err:
        VulnerabilityService.create(BODY, ACTOR)
    assert err.value.status_code == 503
    assert VulnerabilityService.list_all() == []


# Developed by: Marc Bteich
def test_critical_notification(app, recorder):
    VulnerabilityService.create(dict(BODY, severity='Critical'), ACTOR)
    assert recorder.notifications[0]['type'] == 'Vulnerability Alert'
    recorder.responses.pop(('users','/internal/users'))
    with pytest.raises(APIError) as err:
        VulnerabilityService.create(dict(BODY, severity='Critical'), ACTOR)
    assert err.value.status_code == 503


# Developed by: Marc Bteich
def test_lifecycle_and_resolution_date(app, recorder):
    item = VulnerabilityService.create(BODY, ACTOR)
    key = item.id
    with pytest.raises(ValidationError):
        VulnerabilityService.update(key, {'status':'Resolved'}, ACTOR)
    for status in ('Under Investigation','In Progress','Resolved','Closed'):
        item = VulnerabilityService.update(key, {'status':status}, ACTOR)
        assert item.status == status
        if status in ('Resolved','Closed'):
            assert item.resolution_date is not None
    with pytest.raises(ValidationError):
        VulnerabilityService.update(key, {'status':'Open'}, ACTOR)
    assert VulnerabilityService.update(key, {'description':'Updated'}, ACTOR).description == 'Updated'
    VulnerabilityService.delete(key, ACTOR)
    with pytest.raises(NotFoundError):
        VulnerabilityService.get(key)
    assert recorder.actions()[0] == 'VULNERABILITY_CREATED'
    assert recorder.actions()[-1] == 'VULNERABILITY_DELETED'


# Developed by: Marc Bteich
@pytest.mark.parametrize('params', [{'cve':'CVE-2026-1234'}, {'severity':'High'}, {'asset':'1'}, {'status':'Open'}])
def test_search(app, params):
    VulnerabilityService.create(BODY, ACTOR)
    assert len(VulnerabilityService.search(MultiDict(params))) == 1


# Developed by: Marc Bteich
@pytest.mark.parametrize('asset', ['-1','0','1.0','١',str(2**63),'x'])
def test_search_invalid_asset(app, asset):
    with pytest.raises(ValidationError):
        VulnerabilityService.search(MultiDict({'asset':asset}))


# Developed by: Marc Bteich
def test_stats_empty_and_populated(app):
    assert VulnerabilityService.stats()['total_vulnerabilities'] == 0
    VulnerabilityService.create(BODY, ACTOR)
    VulnerabilityService.create(dict(BODY, severity='Critical'), ACTOR)
    result = VulnerabilityService.stats()
    assert result['total_vulnerabilities'] == 2
    assert result['critical_vulnerabilities'] == 1
    assert result['by_status']['Open'] == 2
    assert result['by_severity']['High'] == 1


# Developed by: Marc Bteich
def test_http_crud(client, headers, recorder):
    result = client.post('/vulnerabilities', json=BODY, headers=headers)
    assert result.status_code == 201
    key = result.json['data']['id']
    assert client.get('/vulnerabilities', headers=headers).json['data']['count'] == 1
    assert client.put(f'/vulnerabilities/{key}', json={'cvss_score':8.0}, headers=headers).status_code == 200
    assert client.delete(f'/vulnerabilities/{key}', headers=headers).status_code == 200
    recorder.responses.clear()
    assert client.post('/vulnerabilities', json=BODY, headers=headers).status_code == 503
