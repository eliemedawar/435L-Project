"""Unit and HTTP tests for the Incident Management service. Developed by: Elie Medawar."""
import pytest

from common.enums import INCIDENT_FLOW
from common.errors import ForbiddenError, NotFoundError, ValidationError
from common.testing import auth_header
from services.incidents.service import IncidentService, IncidentWorkflow, ServiceUnavailableError
from services.incidents.tests.conftest import actor


@pytest.fixture
def incident(people, incident_body):
    return IncidentService.create(incident_body, actor(people["rami"]))


@pytest.fixture
def assigned(incident, people):
    return IncidentService.assign(incident.id, {"analyst_id": people["lara"].id}, actor(people["admin"]))


class TestWorkflow:
    def test_full_lifecycle_sets_resolved_at(self, assigned):
        for status in INCIDENT_FLOW[1:]:
            IncidentWorkflow.transition(assigned, status)
            if status == "Resolved":
                assert assigned.resolved_at is not None
        assert assigned.status == "Closed"

    @pytest.mark.parametrize("target", ["Mitigated", "Resolved", "Closed", "Open"])
    def test_steps_cannot_be_skipped_or_reversed(self, assigned, target):
        with pytest.raises(ValidationError, match="next allowed status is 'Under Investigation'"):
            IncidentWorkflow.transition(assigned, target)

    def test_investigation_needs_an_analyst(self, incident):
        with pytest.raises(ValidationError, match="Assign the incident"):
            IncidentWorkflow.transition(incident, "Under Investigation")

    def test_closed_is_final(self, assigned):
        for status in INCIDENT_FLOW[1:]:
            IncidentWorkflow.transition(assigned, status)
        with pytest.raises(ValidationError, match="can no longer change"):
            IncidentWorkflow.transition(assigned, "Open")

    def test_unknown_status(self, assigned):
        with pytest.raises(ValidationError, match="Invalid status"):
            IncidentWorkflow.transition(assigned, "Done")


class TestCreate:
    def test_reporter_comes_from_the_token(self, incident, people, recorder):
        assert incident.reporter_id == people["rami"].id and incident.status == "Open"
        assert recorder.actions() == ["INCIDENT_CREATED"]

    def test_unknown_asset_is_rejected(self, people, incident_body, recorder):
        recorder.responses[("assets", "/internal/assets/9")] = (404, None)
        with pytest.raises(ValidationError, match="Asset with id 9 does not exist"):
            IncidentService.create({**incident_body, "asset_id": 9}, actor(people["rami"]))

    def test_assets_service_down_is_503(self, people, incident_body):
        with pytest.raises(ServiceUnavailableError) as raised:
            IncidentService.create({**incident_body, "asset_id": 5}, actor(people["rami"]))   # no stub = down
        assert raised.value.status_code == 503

    @pytest.mark.parametrize("change, message", [
        ({"severity": "Extreme"}, "Invalid severity"), ({"category": "Aliens"}, "Invalid category"),
        ({"asset_id": "1"}, "positive integer"), ({"asset_id": 0}, "positive integer"),
        ({"reporter_id": 2}, "Unexpected field"),
    ])
    def test_invalid_input(self, people, incident_body, change, message):
        with pytest.raises(ValidationError, match=message):
            IncidentService.create({**incident_body, **change}, actor(people["rami"]))


class TestAssignAndAccess:
    def test_assignment_notifies_the_analyst(self, assigned, people, recorder):
        assert assigned.assigned_analyst_id == people["lara"].id
        assert recorder.notifications[-1]["type"] == "Incident Assignment"
        assert "INCIDENT_ASSIGNED" in recorder.actions()

    def test_only_analysts_can_be_assigned(self, incident, people):
        with pytest.raises(ValidationError, match="not a Security Analyst"):
            IncidentService.assign(incident.id, {"analyst_id": people["maya"].id}, actor(people["admin"]))

    def test_users_service_down_is_503(self, incident, people):
        with pytest.raises(ServiceUnavailableError):
            IncidentService.assign(incident.id, {"analyst_id": 777}, actor(people["admin"]))

    def test_missing_incident(self, people):
        with pytest.raises(NotFoundError):
            IncidentService.assign(999, {"analyst_id": people["lara"].id}, actor(people["admin"]))

    def test_reporter_and_assigned_analyst_can_read_others_cannot(self, assigned, people):
        assert IncidentService.get_for(assigned.id, actor(people["rami"])).id == assigned.id
        assert IncidentService.get_for(assigned.id, actor(people["lara"])).id == assigned.id
        for outsider in ("maya", "omar"):
            with pytest.raises(ForbiddenError):
                IncidentService.get_for(assigned.id, actor(people[outsider]))

    def test_notes_keep_order_and_stop_when_closed(self, assigned, people):
        IncidentService.add_note(assigned.id, {"content": "Isolated host"}, actor(people["lara"]))
        IncidentService.add_note(assigned.id, {"content": "Restored backup"}, actor(people["admin"]))
        assert [n.content for n in assigned.notes] == ["Isolated host", "Restored backup"]
        for status in INCIDENT_FLOW[1:]:
            IncidentWorkflow.transition(assigned, status)
        with pytest.raises(ValidationError, match="Closed"):
            IncidentService.add_note(assigned.id, {"content": "late"}, actor(people["lara"]))

    def test_stats(self, assigned):
        stats = IncidentService.stats()
        assert stats["total_incidents"] == 1 and stats["open_incidents"] == 1
        assert stats["by_severity"]["Medium"] == 1 and stats["unassigned_incidents"] == 0


class TestHttp:
    def test_status_codes(self, client, people, incident_body, assigned):
        rami = auth_header("user", people["rami"].id, "rami")
        assert client.post("/incidents", json=incident_body, headers=rami).status_code == 201
        assert client.post("/incidents", json={**incident_body, "severity": "X"}, headers=rami).status_code == 400
        assert client.post("/incidents", json=incident_body).status_code == 401
        assert client.post("/incidents", json=incident_body,
                           headers=auth_header("analyst", people["lara"].id)).status_code == 403
        assert client.get("/incidents/999", headers=auth_header("admin", people["admin"].id)).status_code == 404
        response = client.post("/incidents", json={**incident_body, "asset_id": 5}, headers=rami)
        assert response.status_code == 503 and "unavailable" in response.get_json()["message"]

    def test_ready_is_503_when_required_services_are_down(self, tmp_path, monkeypatch):
        # The real app declares Users and Assets as required; point both at a closed port.
        from common.testing import make_test_app
        from services.incidents.routes import incidents_bp
        monkeypatch.setenv("USERS_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("ASSETS_URL", "http://127.0.0.1:9")
        app = make_test_app("incidents", incidents_bp, tmp_path=tmp_path, dependencies=("users", "assets"))
        with app.app_context():
            response = app.test_client().get("/ready")
        body = response.get_json()
        assert response.status_code == 503 and body["status"] == "not ready"
        assert body["checks"]["database"]["status"] == "up"
        assert body["checks"]["users"]["status"] == "down" and body["checks"]["assets"]["status"] == "down"
