"""Unit tests for the Notification service layer (business rules and validation). Developed by: Zoulfikar Shokor."""
import pytest

from common.errors import ForbiddenError, NotFoundError, ValidationError
from services.notifications.service import NotificationService
from services.notifications.tests.conftest import actor

SERVICE = {"user_id": None, "username": "internal-service", "role": "service"}


# Developed by: Zoulfikar Shokor
@pytest.fixture
def created(people, body):
    return NotificationService.create(body, actor(people["admin"]))


class TestCreate:
    def test_valid_notification_is_unread(self, created, people):
        assert created.id is not None
        assert created.status == "Unread" and created.read_at is None
        assert created.user_id == people["rami"].id

    def test_admin_creation_is_audit_logged(self, created, recorder):
        assert recorder.actions() == ["NOTIFICATION_CREATED"]

    def test_service_creation_is_not_logged_twice(self, people, body, recorder):
        # Other services already log the event that caused the notification.
        NotificationService.create(body, SERVICE)
        assert recorder.actions() == []

    def test_text_is_trimmed(self, people, body):
        body["title"] = "   Padded title  "
        assert NotificationService.create(body, SERVICE).title == "Padded title"

    @pytest.mark.parametrize("missing", NotificationService.CREATE_FIELDS)
    def test_every_field_is_required(self, people, body, missing):
        del body[missing]
        with pytest.raises(ValidationError, match="Missing required field"):
            NotificationService.create(body, SERVICE)

    def test_unknown_field_is_rejected(self, people, body):
        body["status"] = "Read"          # clients cannot set the status at creation
        with pytest.raises(ValidationError, match="Unexpected field"):
            NotificationService.create(body, SERVICE)

    @pytest.mark.parametrize("user_id", ["2", True, 2.0, [2]])
    def test_user_id_must_be_an_integer(self, people, body, user_id):
        body["user_id"] = user_id
        with pytest.raises(ValidationError, match="must be an integer"):
            NotificationService.create(body, SERVICE)

    def test_recipient_must_exist(self, people, body):
        body["user_id"] = 9999
        with pytest.raises(ValidationError, match="does not exist"):
            NotificationService.create(body, SERVICE)

    @pytest.mark.parametrize("field,value", [("notification_type", "Spam"), ("severity", "critical"),
                                             ("severity", "Urgent")])
    def test_enums_are_exact(self, people, body, field, value):
        body[field] = value
        with pytest.raises(ValidationError, match="Allowed values"):
            NotificationService.create(body, SERVICE)

    @pytest.mark.parametrize("field,limit", [("title", 150), ("message", 1000)])
    def test_length_boundaries(self, people, body, field, limit):
        body[field] = "x" * limit                      # exactly at the limit: accepted
        assert len(getattr(NotificationService.create(dict(body), SERVICE), field)) == limit
        body[field] = "x" * (limit + 1)                # one over: rejected
        with pytest.raises(ValidationError, match=f"at most {limit}"):
            NotificationService.create(body, SERVICE)

    def test_title_must_be_a_string(self, people, body):
        body["title"] = 42
        with pytest.raises(ValidationError, match="must be a string"):
            NotificationService.create(body, SERVICE)


class TestReading:
    def test_get_missing_raises_not_found(self, app):
        with pytest.raises(NotFoundError, match="Notification with id 404 not found"):
            NotificationService.get(404)

    def test_owner_reads_own_notification(self, created, people):
        assert NotificationService.get_for(created.id, actor(people["rami"])).id == created.id

    @pytest.mark.parametrize("role", ["admin", "auditor"])
    def test_admin_and_auditor_read_any(self, created, people, role):
        who = people[role]
        assert NotificationService.get_for(created.id, actor(who)).id == created.id

    def test_other_user_is_forbidden_and_logged(self, created, people, recorder):
        with pytest.raises(ForbiddenError, match="only access your own"):
            NotificationService.get_for(created.id, actor(people["maya"]))
        assert recorder.logs[-1]["action"] == "UNAUTHORIZED_ACCESS"
        assert recorder.logs[-1]["severity"] == "Warning"

    def test_for_user_newest_first(self, people, body):
        first = NotificationService.create(dict(body, title="first"), SERVICE)
        second = NotificationService.create(dict(body, title="second"), SERVICE)
        found = NotificationService.for_user(people["rami"].id, actor(people["rami"]))
        assert [n["id"] for n in found] == [second.id, first.id]

    def test_for_user_status_filter(self, created, people):
        rami = actor(people["rami"])
        assert len(NotificationService.for_user(rami["user_id"], rami, status="Unread")) == 1
        assert NotificationService.for_user(rami["user_id"], rami, status="Read") == []

    def test_for_user_invalid_status(self, created, people):
        rami = actor(people["rami"])
        with pytest.raises(ValidationError, match="Invalid status"):
            NotificationService.for_user(rami["user_id"], rami, status="Archived")

    def test_for_user_of_someone_else_is_forbidden(self, created, people):
        with pytest.raises(ForbiddenError):
            NotificationService.for_user(people["rami"].id, actor(people["lara"]))

    def test_user_with_no_notifications_gets_empty_list(self, people):
        maya = actor(people["maya"])
        assert NotificationService.for_user(maya["user_id"], maya) == []


class TestMarkRead:
    def test_first_mark_changes_status(self, created, people):
        notification, changed = NotificationService.mark_read(created.id, actor(people["rami"]))
        assert changed is True and notification.status == "Read" and notification.read_at is not None

    def test_second_mark_is_idempotent(self, created, people, recorder):
        NotificationService.mark_read(created.id, actor(people["rami"]))
        read_at = created.read_at
        _, changed = NotificationService.mark_read(created.id, actor(people["rami"]))
        assert changed is False and created.read_at == read_at
        assert recorder.actions().count("NOTIFICATION_READ") == 1

    def test_admin_may_mark_any(self, created, people):
        assert NotificationService.mark_read(created.id, actor(people["admin"]))[1] is True

    def test_other_user_cannot_mark(self, created, people):
        with pytest.raises(ForbiddenError, match="mark your own"):
            NotificationService.mark_read(created.id, actor(people["maya"]))
        assert created.status == "Unread"

    def test_missing_notification(self, people):
        with pytest.raises(NotFoundError):
            NotificationService.mark_read(77, actor(people["admin"]))


class TestSearch:
    @pytest.fixture
    def mixed(self, people, body):
        for severity, ntype in (("Low", "System Notification"), ("Critical", "Security Alert"),
                                ("Critical", "Threat Alert")):
            NotificationService.create(dict(body, severity=severity, notification_type=ntype), SERVICE)
        NotificationService.create(dict(body, user_id=people["lara"].id, severity="Critical"), SERVICE)

    def test_by_severity(self, mixed, people):
        assert len(NotificationService.search({"severity": "Critical"}, actor(people["admin"]))) == 3

    def test_combined_criteria(self, mixed, people):
        found = NotificationService.search({"severity": "Critical", "type": "Threat Alert"}, actor(people["admin"]))
        assert len(found) == 1 and found[0]["notification_type"] == "Threat Alert"

    def test_analyst_only_sees_own(self, mixed, people):
        found = NotificationService.search({"severity": "Critical"}, actor(people["lara"]))
        assert [n["user_id"] for n in found] == [people["lara"].id]

    def test_by_user(self, mixed, people):
        assert len(NotificationService.search({"user": str(people["rami"].id)}, actor(people["auditor"]))) == 3

    def test_needs_a_criterion(self, people):
        with pytest.raises(ValidationError, match="at least one search criterion"):
            NotificationService.search({"severity": "   "}, actor(people["admin"]))

    def test_unknown_parameter(self, people):
        with pytest.raises(ValidationError, match="Unexpected field"):
            NotificationService.search({"color": "red"}, actor(people["admin"]))

    def test_user_must_be_numeric(self, people):
        with pytest.raises(ValidationError, match="must be a user id"):
            NotificationService.search({"user": "rami"}, actor(people["admin"]))


class TestDelete:
    def test_delete_removes_and_logs_warning(self, created, people, recorder):
        NotificationService.delete(created.id, actor(people["admin"]))
        with pytest.raises(NotFoundError):
            NotificationService.get(created.id)
        assert recorder.logs[-1]["action"] == "NOTIFICATION_DELETED"
        assert recorder.logs[-1]["severity"] == "Warning"

    def test_delete_missing(self, people):
        with pytest.raises(NotFoundError):
            NotificationService.delete(5, actor(people["admin"]))


class TestSprint2Optimization:
    """The faster list path must return exactly what Notification.to_dict() returned before."""

    def test_rows_match_to_dict(self, people, body):
        from common.db import db
        from models.notifications import Notification
        made = [NotificationService.create(dict(body, severity=s), SERVICE) for s in ("Low", "Critical")]
        NotificationService.mark_read(made[0].id, actor(people["rami"]))       # one row with a read_at value
        rows = NotificationService.for_user(people["rami"].id, actor(people["rami"]))
        assert rows == [db.session.get(Notification, r["id"]).to_dict() for r in rows]
        assert list(rows[0]) == list(made[0].to_dict())                         # same key order in the JSON

    def test_indexes_are_created_once(self, app):
        from services.notifications.indexes import ensure_indexes
        assert ensure_indexes() == ["ix_notifications_user_created", "ix_notifications_severity_created"]
        assert ensure_indexes() == []                                            # repeatable, nothing to do

    def test_inbox_query_no_longer_sorts(self, app):
        from sqlalchemy import text
        from common.db import db
        from services.notifications.indexes import ensure_indexes
        ensure_indexes()
        plan = " ".join(row[-1] for row in db.session.execute(text(
            "EXPLAIN QUERY PLAN SELECT * FROM notifications WHERE user_id=1 ORDER BY created_at DESC, id DESC")))
        assert "ix_notifications_user_created" in plan and "TEMP B-TREE" not in plan
