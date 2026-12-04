"""HTTP tests for the Playbooks routes: status codes, roles and response bodies. Developed by: Zoulfikar Shokor."""
import pytest

from common.testing import auth_header


# Developed by: Zoulfikar Shokor
def headers(user):
    return auth_header(user.role, user.id, user.username)


# Developed by: Zoulfikar Shokor
@pytest.fixture
def created(client, people, playbook_body):
    response = client.post("/playbooks", json=playbook_body, headers=headers(people["admin"]))
    assert response.status_code == 201
    return response.get_json()["data"]


class TestPlaybookEndpoints:
    def test_create_201(self, created, people):
        assert created["created_by"] == people["admin"].id and "actions" not in created

    def test_analyst_cannot_create(self, client, people, playbook_body):
        assert client.post("/playbooks", json=playbook_body, headers=headers(people["lara"])).status_code == 403

    def test_no_token_401(self, client, playbook_body):
        assert client.post("/playbooks", json=playbook_body).status_code == 401

    def test_invalid_body_400(self, client, people):
        response = client.post("/playbooks", json={"name": "x"}, headers=headers(people["admin"]))
        assert response.status_code == 400 and "Missing required field" in response.get_json()["message"]

    @pytest.mark.parametrize("who", ["admin", "lara", "audrey"])
    def test_list_for_allowed_roles(self, client, created, people, who):
        response = client.get("/playbooks", headers=headers(people[who]))
        assert response.status_code == 200 and response.get_json()["data"]["count"] == 1

    def test_plain_user_cannot_list(self, client, people):
        assert client.get("/playbooks", headers=headers(people["rami"])).status_code == 403

    def test_get_includes_actions(self, client, created, people):
        client.post(f"/playbooks/{created['id']}/actions", json={"description": "Isolate", "step_number": 1},
                    headers=headers(people["lara"]))
        data = client.get(f"/playbooks/{created['id']}", headers=headers(people["audrey"])).get_json()["data"]
        assert [a["step_number"] for a in data["actions"]] == [1]

    def test_get_missing_404(self, client, people):
        response = client.get("/playbooks/31337", headers=headers(people["admin"]))
        assert response.status_code == 404 and response.get_json()["message"] == "Playbook 31337 not found"

    def test_delete_200_then_404(self, client, created, people):
        url = f"/playbooks/{created['id']}"
        assert client.delete(url, headers=headers(people["admin"])).status_code == 200
        assert client.get(url, headers=headers(people["admin"])).status_code == 404


class TestActionEndpoints:
    def test_add_action_201(self, client, created, people):
        response = client.post(f"/playbooks/{created['id']}/actions",
                               json={"description": "Isolate", "step_number": 1, "assigned_user_id": people["lara"].id},
                               headers=headers(people["lara"]))
        assert response.status_code == 201 and response.get_json()["data"]["status"] == "Pending"

    def test_duplicate_step_409(self, client, created, people):
        url = f"/playbooks/{created['id']}/actions"
        client.post(url, json={"description": "a", "step_number": 1}, headers=headers(people["lara"]))
        assert client.post(url, json={"description": "b", "step_number": 1},
                           headers=headers(people["lara"])).status_code == 409

    def test_auditor_cannot_add_action(self, client, created, people):
        assert client.post(f"/playbooks/{created['id']}/actions", json={"description": "a", "step_number": 1},
                           headers=headers(people["audrey"])).status_code == 403

    def test_users_service_down_503(self, client, created, people, recorder):
        recorder.responses.clear()               # Users service unreachable
        response = client.post(f"/playbooks/{created['id']}/actions",
                               json={"description": "a", "step_number": 1, "assigned_user_id": people["lara"].id},
                               headers=headers(people["lara"]))
        assert response.status_code == 503
        assert response.get_json()["message"] == "Cannot verify assigned user: Users Service unavailable"

    def test_update_status_flow(self, client, created, people):
        action = client.post(f"/playbooks/{created['id']}/actions",
                             json={"description": "a", "step_number": 1, "assigned_user_id": people["lara"].id},
                             headers=headers(people["lara"])).get_json()["data"]
        url = f"/actions/{action['id']}/status"
        assert client.put(url, json={"status": "Completed"}, headers=headers(people["lara"])).status_code == 400
        assert client.put(url, json={"status": "In Progress"}, headers=headers(people["lara"])).status_code == 200

    def test_update_missing_action_404(self, client, people):
        assert client.put("/actions/5/status", json={"status": "In Progress"},
                          headers=headers(people["lara"])).status_code == 404
