"""Deterministic mock external feed; no real intelligence claims. Developed by: Marc Bteich."""
import time
from flask import Flask, jsonify, request

app = Flask('marc_mock_threat_feed')


# Developed by: Marc Bteich
@app.get('/health')
def health():
    return jsonify(status='up', service='mock-threat-feed')


# Developed by: Marc Bteich
@app.get('/indicators')
def indicators():
    if request.args.get('type') != 'Domain' or request.args.get('value') != 'example.test':
        return jsonify(message='No mock indicator'), 404
    return jsonify(indicator_type='domain', indicator='EXAMPLE.TEST.', severity='HIGH',
                   confidence=92, source='SIDRMS Mock Feed')


# Developed by: Marc Bteich
@app.get('/slow')
def slow():
    time.sleep(2)
    return indicators()


# Developed by: Marc Bteich
@app.get('/invalid')
def invalid():
    return jsonify(indicator_type='domain', indicator='unrelated.test', severity='EXTREME',
                   confidence=999, source='<script>untrusted</script>')


if __name__ == '__main__':
    from waitress import serve
    serve(app, host='0.0.0.0', port=5010, threads=4)
