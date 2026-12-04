"""Threat validation, deduplication and notification rules. Developed by: Marc Bteich."""
import pytest
from werkzeug.datastructures import MultiDict
from common.db import db
from common.errors import APIError, ValidationError, ConflictError, NotFoundError
from services.threats.service import ThreatService, ThreatValidator

BODY = dict(threat_type='Domain', threat_value='Example.TEST.', description='Test indicator', severity='High', source='Lab')
ACTOR = {'user_id': 1}


# Developed by: Marc Bteich
@pytest.mark.parametrize('kind,value,expected', [('Domain','Example.TEST.','example.test'),
    ('IP Address','2001:0db8::1','2001:db8::1'), ('File Hash','A'*64,'a'*64), ('Other','lab-indicator','lab-indicator')])
def test_normalization(kind, value, expected):
    assert ThreatValidator.value(kind, value) == expected


# Developed by: Marc Bteich
@pytest.mark.parametrize('kind,value', [('IP Address','999.1.1.1'), ('IP Address','fe80::1%eth0'),
    ('Domain','-bad.test'), ('Domain','localhost'), ('Domain','a'*64+'.test'), ('File Hash','g'*64), ('Other','x'*256)])
def test_bad_indicator(kind, value):
    with pytest.raises(ValidationError):
        ThreatValidator.value(kind, value)


# Developed by: Marc Bteich
@pytest.mark.parametrize('value', ['A'*32, 'A'*40, 'A'*64])
def test_hash_lengths(value):
    assert ThreatValidator.value('File Hash', value) == value.lower()


# Developed by: Marc Bteich
def test_lengths_and_unknown_fields():
    assert len(ThreatValidator.validate(dict(BODY, description='d'*2000))['description']) == 2000
    for delta in ({'description':'d'*2001}, {'severity':'Extreme'}, {'source':' '}, {'extra':True}):
        with pytest.raises(ValidationError):
            ThreatValidator.validate(dict(BODY, **delta))


# Developed by: Marc Bteich
def test_crud_duplicate_search(app, recorder):
    item = ThreatService.create(BODY, ACTOR)
    key = item.id
    assert item.threat_value == 'example.test'
    with pytest.raises(ConflictError):
        ThreatService.create(dict(BODY, threat_value='EXAMPLE.TEST'), ACTOR)
    assert ThreatService.update(key, {'severity':'Low'}, ACTOR).severity == 'Low'
    for params in ({'value':'example'}, {'type':'Domain'}, {'source':'Lab'}, {'severity':'Low'}):
        assert len(ThreatService.search(MultiDict(params))) == 1
    assert ThreatService.search(MultiDict({'value':'%'})) == []
    assert len(ThreatService.list_all()) == 1
    ThreatService.delete(key, ACTOR)
    with pytest.raises(NotFoundError):
        ThreatService.get(key)
    assert recorder.actions() == ['THREAT_CREATED','THREAT_UPDATED','THREAT_DELETED']


# Developed by: Marc Bteich
def test_critical_notifications_and_outage(app, recorder):
    ThreatService.create(dict(BODY, severity='Critical'), ACTOR)
    assert recorder.notifications[0]['user_id'] == 1
    recorder.responses.clear()
    with pytest.raises(APIError) as err:
        ThreatService.create(dict(BODY, threat_value='other.test', severity='Critical'), ACTOR)
    assert err.value.status_code == 503
    assert len(ThreatService.list_all()) == 1


# Developed by: Marc Bteich
def test_stats_empty_and_populated(app):
    assert ThreatService.stats()['total_threats'] == 0
    ThreatService.create(BODY, ACTOR)
    result = ThreatService.stats()
    assert result['total_threats'] == 1
    assert result['by_type']['Domain'] == 1
    assert result['by_severity']['High'] == 1
    assert result['recently_added'][0]['threat_value'] == 'example.test'


# Developed by: Marc Bteich
def test_recent_statistics_preserve_order_and_limit(app):
    from datetime import datetime
    from models.threats import Threat
    for n in range(7):
        db.session.add(Threat(threat_type='Domain', threat_value=f'n{n}.test', description='Tie ordering',
                              severity='Low', source='Lab', date_added=datetime(2026,1,1)))
    db.session.commit()
    recent = ThreatService.stats()['recently_added']
    assert [row['id'] for row in recent] == [7,6,5,4,3]


# Developed by: Marc Bteich
def test_http_crud(client, headers, recorder):
    response = client.post('/threats', json=BODY, headers=headers)
    assert response.status_code == 201
    key = response.json['data']['id']
    assert client.get('/threats', headers=headers).json['data']['count'] == 1
    assert client.put(f'/threats/{key}', json={'description':'Updated'}, headers=headers).status_code == 200
    assert client.delete(f'/threats/{key}', headers=headers).status_code == 200
    recorder.responses.clear()
    assert client.post('/threats', json=dict(BODY, severity='Critical'), headers=headers).status_code == 503
