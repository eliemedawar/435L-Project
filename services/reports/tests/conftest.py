"""Fixtures for the Security Reports service tests. Developed by: Zoulfikar Shokor.

Reports has no tables of its own: every report is built from the other services' GET /internal/stats.
Those calls are answered by the in-memory recorder from common.testing (stub_clients), so tests are
deterministic and never need the other services running. A service missing from recorder.responses
behaves exactly like a service that is down.
"""
import copy

import pytest

from common.testing import make_test_app, stub_clients
from services.reports.circuit_breaker import BREAKERS
from services.reports.routes_a import reports_a_bp
from services.reports.routes_b import reports_b_bp
from services.reports.routes_breakers import reports_breakers_bp

# Representative /internal/stats payloads, in the exact shape each source service returns.
STATS = {
    "users": {"total_users": 12, "by_role": {"admin": 1, "analyst": 4, "auditor": 2, "user": 5},
              "by_status": {"Active": 10, "Inactive": 1, "Suspended": 1}},
    "assets": {"total_assets": 30, "critical_assets": 6,
               "by_type": {"Server": 10, "Workstation": 15, "Network Device": 3, "Database": 2}},
    "incidents": {"total_incidents": 20, "open_incidents": 8, "unassigned_incidents": 3,
                  "by_severity": {"Low": 5, "Medium": 7, "High": 5, "Critical": 3},
                  "by_status": {"Open": 4, "Under Investigation": 2, "Mitigated": 2, "Resolved": 5, "Closed": 7},
                  "by_category": {"Malware": 6, "Phishing": 9, "Other": 5}},
    "threats": {"total_threats": 14, "by_severity": {"Low": 2, "Medium": 4, "High": 5, "Critical": 3},
                "by_type": {"IP Address": 6, "Domain": 5, "File Hash": 3}, "recently_added": []},
    "logs": {"total_activities": 400, "login_attempts": 80, "successful_logins": 68, "failed_logins": 12,
             "unauthorized_attempts": 9, "by_severity": {"Information": 350, "Warning": 45, "Error": 5},
             "by_service": {"users": 200, "incidents": 120, "assets": 80},
             "most_performed_actions": [{"action": "LOGIN_SUCCESS", "count": 68}]},
    "vulnerabilities": {"total_vulnerabilities": 11, "critical_vulnerabilities": 2,
                        "by_severity": {"Low": 3, "Medium": 4, "High": 2, "Critical": 2},
                        "by_status": {"Open": 5, "Under Investigation": 2, "In Progress": 1, "Resolved": 2,
                                      "Closed": 1}},
}


# Developed by: Zoulfikar Shokor
@pytest.fixture(autouse=True)
def fresh_breakers(monkeypatch):
    """Breakers are process-wide: every test starts with new, closed ones and the default settings."""
    settings = ("CB_FAILURE_THRESHOLD", "CB_RECOVERY_TIMEOUT", "CB_FALLBACK_MAX_AGE")
    for name in settings:
        monkeypatch.delenv(name, raising=False)
    BREAKERS.configure()
    yield BREAKERS
    for name in settings:                        # a test may have set invalid values on purpose
        monkeypatch.delenv(name, raising=False)
    BREAKERS.configure()


# Developed by: Zoulfikar Shokor
@pytest.fixture
def recorder(monkeypatch):
    return stub_clients(monkeypatch, "services.reports.routes_a", "services.reports.routes_breakers")


# Developed by: Zoulfikar Shokor
@pytest.fixture
def sources(recorder):
    """All six source services up. Delete a key to simulate that service being down."""
    for service, stats in STATS.items():
        recorder.responses[(service, "/internal/stats")] = (200, copy.deepcopy(stats))
    return recorder.responses


# Developed by: Zoulfikar Shokor
@pytest.fixture
def app(tmp_path, recorder):
    app = make_test_app("reports", reports_a_bp, reports_b_bp, reports_breakers_bp, tmp_path=tmp_path)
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
def down(responses, service):
    """Simulate a source service that cannot be reached."""
    responses.pop((service, "/internal/stats"), None)
