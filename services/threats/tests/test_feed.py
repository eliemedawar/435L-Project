"""Untrusted-feed handling. Developed by: Marc Bteich."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
import requests
from common.errors import APIError, ValidationError
from services.threats.feed import enrich, normalize, MAX_BYTES

ITEM = SimpleNamespace(id=1, threat_type='Domain', threat_value='example.test')
PAYLOAD = dict(indicator_type='domain', indicator='EXAMPLE.TEST.', severity='HIGH', confidence=92, source='SIDRMS Mock Feed')


# Developed by: Marc Bteich
def test_normalize():
    result = normalize(PAYLOAD, ITEM)
    assert result['threat_value'] == 'example.test'
    assert result['severity'] == 'High'
    assert result['source'] == 'SIDRMS Mock Feed'
    assert result['advisory'] is True


# Developed by: Marc Bteich
@pytest.mark.parametrize('delta', [{'indicator':'different.test'}, {'indicator_type':'bad'}, {'severity':'Extreme'},
    {'confidence':-1}, {'confidence':101}, {'confidence':True}, {'source':'<script>alert(1)</script>'},
    {'source':'Lab\nInjected'}, {'extra':'unknown'}, {'indicator':None}])
def test_reject_unsafe_data(delta):
    with pytest.raises(ValidationError):
        normalize(dict(PAYLOAD, **delta), ITEM)


# Developed by: Marc Bteich
def response(monkeypatch, body=None, code=200, content_type='application/json'):
    result = MagicMock()
    result.__enter__.return_value = result
    result.status_code = code
    result.headers = {'Content-Type':content_type}
    result.iter_content.return_value = [json.dumps(PAYLOAD).encode() if body is None else body]
    get = MagicMock(return_value=result)
    monkeypatch.setattr('services.threats.feed.requests.get', get)
    return get


# Developed by: Marc Bteich
def test_retrieve_boundaries(monkeypatch):
    get = response(monkeypatch)
    assert enrich(ITEM)['confidence'] == 92
    kwargs = get.call_args.kwargs
    assert kwargs['timeout'] == (1,1)
    assert kwargs['allow_redirects'] is False
    assert 'Authorization' not in kwargs['headers']


# Developed by: Marc Bteich
@pytest.mark.parametrize('body,code,kind,expected', [(b'x'*(MAX_BYTES+1),200,'application/json',502),
    (b'{bad',200,'application/json',502), (b'{}',200,'text/html',502), (b'{}',302,'application/json',503),
    (b'{}',500,'application/json',503), (b'{}',404,'application/json',404),
    (b'[]',200,'application/json',502), (b'null',200,'application/json',502)],
    ids=['oversize','malformed','html','redirect','upstream500','not-found','array','null'])
def test_failed_retrieval(monkeypatch, body, code, kind, expected):
    response(monkeypatch, body, code, kind)
    with pytest.raises(APIError) as err:
        enrich(ITEM)
    assert err.value.status_code == expected


# Developed by: Marc Bteich
@pytest.mark.parametrize('failure', [requests.Timeout('secret-url'), requests.ConnectionError('secret-path')])
def test_timeout_and_down(monkeypatch, failure):
    monkeypatch.setattr('services.threats.feed.requests.get', MagicMock(side_effect=failure))
    with pytest.raises(APIError) as err:
        enrich(ITEM)
    assert err.value.status_code == 503
    assert 'secret' not in str(err.value)


# Developed by: Marc Bteich
def test_configuration_and_route(client, headers, monkeypatch):
    from services.threats.tests.test_service import BODY
    created = client.post('/threats', json=BODY, headers=headers)
    key = created.json['data']['id']
    assert client.post(f'/threats/{key}/enrich').status_code == 401
    response(monkeypatch)
    assert client.post(f'/threats/{key}/enrich', headers=headers).status_code == 200
    monkeypatch.setenv('THREAT_FEED_URL','file:///etc/passwd')
    assert client.post(f'/threats/{key}/enrich', headers=headers).status_code == 503
