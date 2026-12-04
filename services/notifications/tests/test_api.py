"""HTTP tests for the Notification service routes (status codes, roles, response shape). Developed by: Zoulfikar Shokor."""
import pytest

from common.testing import auth_header, service_header


# Developed by: Zoulfikar Shokor
def headers(user):
    return auth_header(user.role, user.id, user.username)


# Developed by: Zoulfikar Shokor
@pytest.fixture
def created(client, people, body):
    response = client.post("/notifications", json=body, headers=headers(people["admin"]))
    assert response.status_code == 201
    return response.get_json()["data"]


class TestCreateEndpoint:
    def test_admin_creates_201(self, created, people):
        assert created["status"] == "Unread" and created["user_id"] == people["rami"].id

    def test_other_service_creates_with_service_key(self, client, people, body):
        response = client.post("/notifications", json=body, headers=service_header())
        assert response.status_code == 201

    def test_wrong_service_key_is_401(self, client, people, body):
        response = client.post("/notifications", json=body, headers={"X-Service-Key": "wrong"})
        assert response.status_code == 401

    def test_missing_token_is_401(self, client, people, body):
        response = client.post("/notifications", json=body)
        assert response.status_code == 401
        assert response.get_json() == {"status": "error", "message":
                                        "Missing authentication token (use 'Authorization: Bearer <token>')"}

    def test_garbage_token_is_401(self, client, body):
        response = client.post("/notifications", json=body, headers={"Authorization": "Bearer not.a.jwt"})
        assert response.status_code == 401

    @pytest.mark.parametrize("role", ["analyst", "user", "auditor"])
    def test_non_admin_is_403(self, client, people, body, role, recorder):
        who = {"analyst": people["lara"], "user": people["maya"], "auditor": people["audrey"]}[role]
        response = client.post("/notifications", json=body, headers=headers(who))
        assert response.status_code == 403
        assert recorder.actions() == ["UNAUTHORIZED_ACCESS"]

    def test_malformed_json_is_400(self, client, people):
        response = client.post("/notifications", data="{not json", content_type="application/json",
                               headers=headers(people["admin"]))
        assert response.status_code == 400
        assert response.get_json()["message"] == "Request body must be a valid JSON object"

    def test_empty_body_is_400(self, client, people):
        response = client.post("/notifications", json={}, headers=headers(people["admin"]))
        assert response.status_code == 400


class TestReadEndpoints:
    def test_owner_gets_one(self, client, created, people):
        response = client.get(f"/notifications/{created['id']}", headers=headers(people["rami"]))
        assert response.status_code == 200 and response.get_json()["data"]["id"] == created["id"]

    def test_missing_is_404(self, client, people):
        response = client.get("/notifications/999", headers=headers(people["admin"]))
        assert response.status_code == 404
        assert response.get_json()["status"] == "error"

    def test_someone_elses_is_403(self, client, created, people):
        response = client.get(f"/notifications/{created['id']}", headers=headers(people["maya"]))
        assert response.status_code == 403

    def test_user_list_counts(self, client, created, people):
        response = client.get(f"/notifications/user/{people['rami'].id}", headers=headers(people["rami"]))
        data = response.get_json()
        assert response.status_code == 200 and data["data"]["count"] == 1
        assert data["message"] == f"1 notification(s) found for user {people['rami'].id}"

    def test_user_list_empty_message(self, client, people):
        response = client.get(f"/notifications/user/{people['maya'].id}", headers=headers(people["maya"]))
        assert response.get_json()["message"] == f"No notifications found for user {people['maya'].id}"

    def test_user_list_bad_status_is_400(self, client, people):
        response = client.get(f"/notifications/user/{people['rami'].id}?status=Gone",
                              headers=headers(people["rami"]))
        assert response.status_code == 400

    def test_search_endpoint(self, client, created, people):
        response = client.get("/notifications/search?severity=High", headers=headers(people["auditor"]))
        assert response.status_code == 200 and response.get_json()["data"]["count"] == 1

    def test_search_without_criteria_is_400(self, client, people):
        assert client.get("/notifications/search", headers=headers(people["admin"])).status_code == 400

    def test_plain_user_cannot_search(self, client, people):
        assert client.get("/notifications/search?severity=High", headers=headers(people["rami"])).status_code == 403

    def test_non_numeric_id_is_404(self, client, people):
        assert client.get("/notifications/abc", headers=headers(people["admin"])).status_code == 404


class TestWriteEndpoints:
    def test_mark_read_twice(self, client, created, people):
        url = f"/notifications/{created['id']}/read"
        first = client.put(url, headers=headers(people["rami"]))
        second = client.put(url, headers=headers(people["rami"]))
        assert first.get_json()["message"] == "Notification marked as read"
        assert second.get_json()["message"] == "Notification was already marked as read"

    def test_auditor_cannot_mark_read(self, client, created, people):
        assert client.put(f"/notifications/{created['id']}/read",
                          headers=headers(people["auditor"])).status_code == 403

    def test_delete_then_404(self, client, created, people):
        url = f"/notifications/{created['id']}"
        assert client.delete(url, headers=headers(people["admin"])).status_code == 200
        assert client.delete(url, headers=headers(people["admin"])).status_code == 404

    def test_wrong_method_is_405(self, client, people):
        response = client.patch("/notifications/1", headers=headers(people["admin"]))
        assert response.status_code == 405


class TestHealth:
    def test_health_is_public(self, client):
        assert client.get("/health").get_json()["service"] == "notifications"

    def test_ready_checks_database(self, client):
        response = client.get("/ready")
        assert response.status_code == 200
        assert response.get_json()["checks"]["database"]["status"] == "up"
