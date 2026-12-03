"""Tests for the Security Response Recommendation enhancement (rules, data sources, failures, roles).
Developed by: Zoulfikar Shokor.

The Incidents service is replaced by `incidents` (a dict of incident id -> (status, data)) and the Assets
service by recorder.responses, so every rule is checked deterministically."""
import pytest

from common.testing import auth_header
from models.playbooks import Playbook, ResponseAction
from services.playbooks.recommendations import RecommendationService
from common.errors import ValidationError

URL = "/playbooks/recommendations"


# Developed by: Zoulfikar Shokor
@pytest.fixture
def catalogue(people):
    """Seven playbooks covering the cases the rules distinguish."""
    from common.db import db
    specs = [("Ransomware - critical", "Malware", "Critical", 4), ("Malware - high", "Malware", "High", 2),
             ("Malware - low", "Malware", "Low", 1), ("Malware - critical draft", "Malware", "Critical", 0),
             ("Generic triage", "Other", "Medium", 3), ("Phishing response", "Phishing", "High", 5),
             ("DoS mitigation", "Denial of Service", "Critical", 2)]
    made = {}
    for name, category, severity, steps in specs:
        playbook = Playbook(name=name, description="d", incident_category=category, severity=severity,
                            created_by=people["admin"].id)
        db.session.add(playbook)
        db.session.flush()
        for step in range(1, steps + 1):
            db.session.add(ResponseAction(playbook_id=playbook.id, description="s", step_number=step,
                                          status="Pending", execution_history=[]))
        made[name] = playbook.id
    db.session.commit()
    return made


# Developed by: Zoulfikar Shokor
@pytest.fixture
def incidents(monkeypatch):
    """Fake Incidents service. Also records the Authorization header it receives."""
    known = {}
    seen = []

    def fake_fetch(incident_id, authorization):
        seen.append(authorization)
        return known.get(incident_id, (404, None))
    monkeypatch.setattr("services.playbooks.recommendations.fetch_incident", fake_fetch)
    known["seen"] = seen
    return known


# Developed by: Zoulfikar Shokor
def incident(incident_id=7, category="Malware", severity="Critical", status="Open", asset_id=3):
    return (200, {"id": incident_id, "title": "Ransomware on FS-01", "category": category, "severity": severity,
                  "status": status, "asset_id": asset_id, "description": "not copied into the answer"})


# Developed by: Zoulfikar Shokor
def ask(client, query, role="analyst", user_id=2):
    return client.get(f"{URL}?{query}", headers=auth_header(role, user_id, f"{role}{user_id}"))


class TestPriorityRules:
    @pytest.mark.parametrize("severity,criticality,level,hours", [
        ("Critical", "Critical", "P1", 1), ("Critical", "High", "P1", 1), ("High", "Critical", "P1", 1),
        ("Critical", None, "P2", 4), ("High", "High", "P2", 4), ("Medium", "Critical", "P2", 4),
        ("High", "Low", "P3", 24), ("Medium", "High", "P3", 24),
        ("Medium", "Low", "P4", 72), ("Low", "High", "P4", 72), ("Low", None, "P4", 72)])
    def test_matrix(self, severity, criticality, level, hours):
        result = RecommendationService.priority(severity, criticality)
        assert (result["level"], result["respond_within_hours"]) == (level, hours)

    @pytest.mark.parametrize("status", ["Resolved", "Closed"])
    def test_finished_incident_needs_no_response(self, status):
        result = RecommendationService.priority("Critical", "Critical", status)
        assert result["level"] == "P4" and result["respond_within_hours"] is None
        assert f"already {status}" in result["reasons"][-1]

    def test_reasons_explain_the_score(self):
        assert RecommendationService.priority("High", "Critical")["reasons"] == [
            "High severity: +3", "Critical asset criticality: +2"]


class TestPlaybookRanking:
    def test_best_match_first(self, catalogue):
        names = [r["name"] for r in RecommendationService.rank_playbooks("Malware", "Critical", 10)]
        # same category+severity with steps, same+severity draft (no steps), one level away, generic, far away
        assert names == ["Ransomware - critical", "Malware - critical draft", "Malware - high",
                         "Malware - low", "Generic triage"]

    def test_scores_and_reasons(self, catalogue):
        top = RecommendationService.rank_playbooks("Malware", "Critical", 1)[0]
        assert top["match_score"] == 16 and top["steps"] == 4
        assert top["reasons"] == ["written for Malware incidents (+10)", "rated Critical, same severity (+5)",
                                  "4 response step(s) defined (+1)"]

    def test_draft_without_steps_is_flagged(self, catalogue):
        draft = next(r for r in RecommendationService.rank_playbooks("Malware", "Critical", 10) if r["steps"] == 0)
        assert draft["reasons"][-1].startswith("no response steps defined yet")

    def test_other_categories_are_excluded(self, catalogue):
        names = {r["name"] for r in RecommendationService.rank_playbooks("Phishing", "High", 10)}
        assert names == {"Phishing response", "Generic triage"}

    def test_category_without_playbooks_falls_back_to_generic(self, catalogue):
        result = RecommendationService.rank_playbooks("Data Leakage", "High", 10)
        assert [r["name"] for r in result] == ["Generic triage"] and result[0]["match_score"] == 2 + 3 + 1

    def test_limit(self, catalogue):
        assert len(RecommendationService.rank_playbooks("Malware", "High", 2)) == 2


class TestByIncident:
    def test_full_recommendation(self, client, catalogue, incidents, recorder):
        incidents[7] = incident()
        recorder.responses[("assets", "/internal/assets/3")] = (200, {"id": 3, "criticality": "High"})
        response = ask(client, "incident_id=7")
        data = response.get_json()["data"]
        assert response.status_code == 200
        assert data["incident"] == {"id": 7, "title": "Ransomware on FS-01", "category": "Malware",
                                    "severity": "Critical", "status": "Open", "asset_id": 3}
        assert data["asset_criticality"] == "High" and data["priority"]["level"] == "P1"
        assert data["count"] == 3 and data["recommendations"][0]["name"] == "Ransomware - critical"
        assert response.get_json()["message"] == "3 playbook(s) recommended; remediation priority P1 (Critical)"

    def test_callers_token_is_forwarded(self, client, catalogue, incidents, recorder):
        incidents[7] = incident(asset_id=None)
        ask(client, "incident_id=7", role="analyst", user_id=2)
        assert incidents["seen"][0].startswith("Bearer ")

    def test_incident_without_asset(self, client, catalogue, incidents):
        incidents[7] = incident(asset_id=None)
        data = ask(client, "incident_id=7").get_json()["data"]
        assert data["asset_criticality"] is None and data["priority"]["level"] == "P2"
        assert data["notes"] == ["Incident has no affected asset: no criticality bonus"]

    def test_assets_service_down_degrades(self, client, catalogue, incidents):
        incidents[7] = incident()                       # asset 3, but no Assets stub = service down
        response = ask(client, "incident_id=7")
        data = response.get_json()["data"]
        assert response.status_code == 200 and data["priority"]["level"] == "P2"
        assert "Assets Service unavailable" in data["notes"][0]

    def test_resolved_incident(self, client, catalogue, incidents):
        incidents[7] = incident(status="Resolved", asset_id=None)
        assert ask(client, "incident_id=7").get_json()["data"]["priority"]["respond_within_hours"] is None

    @pytest.mark.parametrize("answer,code", [((404, None), 404), ((403, None), 403), ((401, None), 401),
                                             ((None, None), 503), ((500, None), 503)])
    def test_incidents_service_answers(self, client, catalogue, incidents, answer, code):
        incidents[9] = answer
        response = ask(client, "incident_id=9")
        assert response.status_code == code and response.get_json()["status"] == "error"

    def test_incidents_down_message(self, client, incidents):
        incidents[9] = (None, None)
        assert ask(client, "incident_id=9").get_json()["message"] == \
            "Cannot load incident 9: Incidents Service unavailable"


class TestByCriteria:
    def test_criteria(self, client, catalogue):
        data = ask(client, "category=Phishing&severity=High&asset_criticality=Critical&limit=5").get_json()["data"]
        assert data["criteria"] == {"category": "Phishing", "severity": "High", "asset_criticality": "Critical"}
        assert data["priority"]["level"] == "P1" and data["count"] == 2

    def test_no_playbooks_at_all(self, client, people):
        data = ask(client, "category=Malware&severity=Low").get_json()["data"]
        assert data["count"] == 0 and data["notes"][0].startswith("No playbook covers Malware")


class TestValidation:
    @pytest.mark.parametrize("query,message", [
        ("", "Give either"), ("incident_id=3&category=Malware", "Give either"),
        ("incident_id=abc", "positive integer"), ("incident_id=0", "positive integer"),
        ("incident_id=-4", "positive integer"), (f"incident_id={2**63}", "positive integer"),
        ("category=Malware", "Missing required parameter(s): severity"),
        ("category=Ransomware&severity=High", "Invalid category"), ("category=Malware&severity=severe", "Invalid severity"),
        ("category=Malware&severity=High&asset_criticality=Huge", "Invalid asset_criticality"),
        ("category=Malware&severity=High&limit=0", "'limit'"), ("category=Malware&severity=High&limit=11", "'limit'"),
        ("category=Malware&severity=High&sort=name", "Unexpected field")])
    def test_bad_queries_are_400(self, client, people, query, message):
        response = ask(client, query)
        assert response.status_code == 400 and message in response.get_json()["message"]

    def test_limit_boundaries(self):
        assert RecommendationService._parse({"category": "Malware", "severity": "Low", "limit": "10"})["limit"] == 10
        with pytest.raises(ValidationError):
            RecommendationService._parse({"category": "Malware", "severity": "Low", "limit": "1.5"})


class TestRoles:
    @pytest.mark.parametrize("role", ["admin", "analyst", "auditor"])
    def test_allowed(self, client, people, role):
        assert ask(client, "category=Malware&severity=High", role=role).status_code == 200

    def test_plain_user_forbidden(self, client, people, recorder):
        assert ask(client, "category=Malware&severity=High", role="user").status_code == 403
        assert recorder.actions() == ["UNAUTHORIZED_ACCESS"]

    def test_no_token(self, client):
        assert client.get(f"{URL}?category=Malware&severity=High").status_code == 401
