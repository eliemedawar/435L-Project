"""Unit and HTTP tests for the Audit Logging service. Developed by: Elie Medawar."""
from datetime import date, timedelta

import pytest

from common.db import db
from common.errors import NotFoundError, ValidationError
from common.testing import auth_header, service_header
from models.logs import Log
from services.logs.service import LogService, LogValidator


class TestValidator:
    def test_action_is_normalized_to_upper_case(self):
        assert LogValidator.action(" login_failed ") == "LOGIN_FAILED"

    @pytest.mark.parametrize("action", ["ab", "drop table;", "1STARTS_WITH_DIGIT", "x" * 51, None])
    def test_invalid_actions(self, action):
        with pytest.raises(ValidationError):
            LogValidator.action(action)

    def test_related_service_must_be_one_of_the_nine(self):
        assert LogValidator.service("assets") == "assets"
        with pytest.raises(ValidationError, match="related_service"):
            LogValidator.service("pizza")

    @pytest.mark.parametrize("value", ["17/10/2026", "2026-13-01", "", None])
    def test_bad_dates(self, value):
        with pytest.raises(ValidationError, match="YYYY-MM-DD"):
            LogValidator.parse_date(value, "date")


class TestCreate:
    def test_admin_record_keeps_a_username_snapshot(self, app, log_body):
        log = LogService.create(log_body, from_service=False)
        assert log.username == "rami" and log.action == "ACCOUNT_REVIEW"

    def test_admin_must_name_a_user(self, app, log_body):
        body = dict(log_body)
        del body["user_id"]
        with pytest.raises(ValidationError, match="user_id"):
            LogService.create(body, from_service=False)

    def test_services_may_log_without_a_user(self, app, log_body):
        log = LogService.create({**log_body, "user_id": None}, from_service=True)
        assert log.user_id is None and log.username is None

    @pytest.mark.parametrize("change, message", [
        ({"user_id": 999}, "does not exist"),
        ({"user_id": "1"}, "must be an integer"),
        ({"user_id": True}, "must be an integer"),
        ({"severity": "Huge"}, "Invalid severity"),
        ({"extra": 1}, "Unexpected field"),
    ])
    def test_invalid_records(self, app, log_body, change, message):
        with pytest.raises(ValidationError, match=message):
            LogService.create({**log_body, **change}, from_service=False)


class TestQueriesAndProtection:
    @pytest.fixture
    def records(self, app, log_body):
        LogService.create(log_body, from_service=False)
        LogService.create({**log_body, "action": "LOGIN_FAILED", "severity": "Warning"}, from_service=False)
        LogService.create({**log_body, "user_id": None, "action": "SYSTEM_EVENT"}, from_service=True)

    def test_search_filters_are_combined(self, app, records):
        assert len(LogService.search({"user": "rami"})) == 2
        assert len(LogService.search({"user": "rami", "severity": "Warning"})) == 1
        assert len(LogService.search({"action": "login_failed"})) == 1

    def test_search_by_date_and_range(self, app, records):
        today = date.today()
        assert len(LogService.search({"date": today.isoformat()})) == 3
        assert len(LogService.search({"date_from": (today - timedelta(days=1)).isoformat(),
                                      "date_to": today.isoformat()})) == 3
        assert LogService.search({"date": (today - timedelta(days=1)).isoformat()}) == []

    @pytest.mark.parametrize("params, message", [({}, "at least one"), ({"colour": "red"}, "Unexpected"),
                                                 ({"severity": "Huge"}, "Invalid severity")])
    def test_bad_searches(self, app, params, message):
        with pytest.raises(ValidationError, match=message):
            LogService.search(params)

    def test_logs_by_user_is_empty_for_a_user_without_logs(self, app, records, users):
        assert LogService.by_user(users["admin"].id) == []

    def test_records_cannot_be_modified(self, app, records):
        log = Log.query.first()
        log.description = "tampered"
        with pytest.raises(ValueError, match="cannot be modified"):
            db.session.commit()
        db.session.rollback()

    def test_delete_is_itself_audited(self, app, records, admin_actor, recorder):
        log_id = Log.query.first().id
        LogService.delete(log_id, admin_actor)
        assert recorder.actions() == ["LOG_DELETED"]
        with pytest.raises(NotFoundError):
            LogService.get(log_id)

    def test_deleting_a_user_keeps_their_history(self, app, records, users):
        db.session.delete(users["rami"])
        db.session.commit()
        kept = LogService.search({"user": "rami"})
        assert len(kept) == 2 and all(log["user_id"] is None for log in kept)

    def test_stats(self, app, records):
        stats = LogService.stats()
        assert stats["total_activities"] == 3
        assert stats["failed_logins"] == 1 and stats["by_severity"]["Warning"] == 1


class TestHttp:
    def test_status_codes(self, client, users, log_body):
        admin = auth_header("admin", users["admin"].id, "admin")
        assert client.post("/logs", json=log_body, headers=admin).status_code == 201
        assert client.post("/logs", json={**log_body, "severity": "Huge"}, headers=admin).status_code == 400
        assert client.get("/logs").status_code == 401
        assert client.get("/logs", headers=auth_header("analyst", 9)).status_code == 403
        assert client.get("/logs/999", headers=admin).status_code == 404
        assert client.put("/logs/1", json={"description": "x"}, headers=admin).status_code == 405

    def test_service_key_can_log_a_failed_login_without_a_user(self, client, log_body):
        response = client.post("/logs", json={**log_body, "user_id": None, "action": "LOGIN_FAILED"},
                               headers=service_header())
        assert response.status_code == 201
