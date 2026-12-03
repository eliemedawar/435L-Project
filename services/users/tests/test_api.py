"""HTTP-level tests for the Users endpoints and status codes. Developed by: Elie Medawar."""
import pytest

from common.testing import auth_header, service_header
from services.users.tests.conftest import ADMIN_PASSWORD


def test_register_201(client, register_body):
    response = client.post("/users/register", json=register_body)
    assert response.status_code == 201
    assert "password_hash" not in response.get_json()["data"]


@pytest.mark.parametrize("body, status", [
    ({}, 400),                                   # empty body
    ({"username": "x"}, 400),                    # missing fields
])
def test_register_bad_requests(client, body, status):
    response = client.post("/users/register", json=body)
    assert response.status_code == status
    assert response.get_json()["status"] == "error"


def test_non_json_body_is_400(client):
    assert client.post("/users/register", data="not json").status_code == 400


def test_login_200_then_wrong_password_401(client, admin):
    ok = client.post("/users/login", json={"username": "admin", "password": ADMIN_PASSWORD})
    assert ok.status_code == 200 and ok.get_json()["data"]["token_type"] == "Bearer"
    bad = client.post("/users/login", json={"username": "admin", "password": "Wrong!Passw0rd"})
    assert bad.status_code == 401


def test_missing_and_invalid_tokens_are_401(client):
    assert client.get("/users").status_code == 401
    assert client.get("/users", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401


def test_role_checks_403_and_200(client, admin):
    assert client.get("/users", headers=auth_header("user", 50)).status_code == 403
    response = client.get("/users", headers=auth_header("admin", admin.id, "admin"))
    assert response.status_code == 200 and response.get_json()["data"]["count"] == 1


def test_unknown_user_404_and_unknown_url_404(client, admin):
    headers = auth_header("admin", admin.id, "admin")
    assert client.get("/users/ghost", headers=headers).status_code == 404
    assert client.get("/nothing-here").status_code == 404


def test_wrong_method_405(client):
    assert client.patch("/users/1").status_code == 405


def test_internal_endpoints_need_the_service_key(client, admin):
    assert client.get("/internal/stats", headers=auth_header("admin")).status_code == 401
    assert client.get("/internal/stats", headers=service_header()).status_code == 200


def test_health_and_ready(client):
    assert client.get("/health").get_json()["status"] == "up"
    ready = client.get("/ready")
    assert ready.status_code == 200 and ready.get_json()["checks"]["database"]["status"] == "up"
