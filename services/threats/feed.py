"""Bounded, validated external indicator enrichment. Developed by: Marc Bteich."""
import json
import os
import re
from urllib.parse import urlsplit
import requests
from common.enums import SEVERITIES
from common.errors import APIError, ValidationError
from services.threats.service import ThreatValidator

MAX_BYTES = 32768
KINDS = {'ip address':'IP Address', 'domain':'Domain', 'file hash':'File Hash',
         'malware signature':'Malware Signature', 'other':'Other'}


# Developed by: Marc Bteich
def normalize(payload, item):
    required = {'indicator_type', 'indicator', 'severity', 'confidence', 'source'}
    if not isinstance(payload, dict) or set(payload) != required:
        raise ValidationError('Invalid feed fields')
    kind = KINDS.get(str(payload['indicator_type']).strip().lower())
    if kind is None:
        raise ValidationError('Invalid feed indicator type')
    value = ThreatValidator.value(kind, payload['indicator'])
    severity = str(payload['severity']).strip().title()
    if severity not in SEVERITIES:
        raise ValidationError('Invalid feed severity')
    confidence = payload['confidence']
    if type(confidence) is not int or not 0 <= confidence <= 100:
        raise ValidationError('Invalid feed confidence')
    source = payload['source']
    if not isinstance(source, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 .:/_-]{0,149}', source):
        raise ValidationError('Invalid feed attribution')
    if kind != item.threat_type or value != item.threat_value:
        raise ValidationError('Feed returned a different indicator')
    return dict(threat_id=item.id, threat_type=kind, threat_value=value, severity=severity,
                confidence=confidence, source=source, advisory=True,
                note='External advisory; stored severity and source are unchanged')


# Developed by: Marc Bteich
def enrich(item):
    url = os.getenv('THREAT_FEED_URL', 'http://127.0.0.1:5010/indicators')
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise APIError('Threat feed configuration is invalid', 503)
    try:
        # URL is operator configured, never accepted from the API caller. No auth credentials are forwarded.
        with requests.get(url, params={'type': item.threat_type, 'value': item.threat_value},
                          headers={'Accept':'application/json'}, timeout=(1.0, 1.0),
                          allow_redirects=False, stream=True) as response:
            if response.status_code == 404:
                raise APIError('No matching indicator in the threat feed', 404)
            if response.status_code != 200:
                raise APIError('Threat feed temporarily unavailable', 503)
            if response.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
                raise APIError('Threat feed returned invalid data', 502)
            raw = bytearray()
            for chunk in response.iter_content(chunk_size=1024):
                raw.extend(chunk)
                if len(raw) > MAX_BYTES:
                    raise APIError('Threat feed returned invalid data', 502)
            payload = json.loads(raw)
        return normalize(payload, item)
    except requests.RequestException:
        raise APIError('Threat feed temporarily unavailable or timed out', 503) from None
    except (ValidationError, ValueError, TypeError, UnicodeError):
        raise APIError('Threat feed returned invalid data', 502) from None
