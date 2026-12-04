"""Unit tests for Playbooks business rules: validation, action workflow, execution history and safe deletion.
Developed by: Zoulfikar Shokor."""
import pytest

from common.errors import APIError, ConflictError, NotFoundError, ValidationError
from models.playbooks import Playbook, ResponseAction
from services.playbooks.service import PlaybookService, PlaybookValidator
from services.playbooks.tests.conftest import actor


# Developed by: Zoulfikar Shokor
@pytest.fixture
def playbook(people, playbook_body):
    return PlaybookService.create(playbook_body, actor(people["admin"]))


# Developed by: Zoulfikar Shokor
@pytest.fixture
def action(playbook, people):
    return PlaybookService.add_action(playbook.id, {"description": "Isolate the host", "step_number": 1},
                                      actor(people["lara"]))


class TestPositiveIntegers:
    @pytest.mark.parametrize("value", [1, 7, 2**63 - 1])
    def test_accepted(self, value):
        assert PlaybookValidator.positive(value, "step_number") == value

    @pytest.mark.parametrize("value", [0, -1, 2**63, True, "1", 1.0, None])
    def test_rejected(self, value):
        with pytest.raises(ValidationError, match="positive 64-bit integer"):
            PlaybookValidator.positive(value, "step_number")


class TestAssignedUserCheck:
    def test_active_user(self, people):
        assert PlaybookValidator.user(people["lara"].id) == people["lara"].id

    def test_unknown_user(self, people, recorder):
        recorder.responses[("users", "/internal/users/99")] = (404, None)
        with pytest.raises(ValidationError, match="does not exist"):
            PlaybookValidator.user(99)

    def test_suspended_user(self, people):
        with pytest.raises(ValidationError, match="must be Active"):
            PlaybookValidator.user(people["sami"].id)

    def test_users_service_down_is_503(self, app):
        with pytest.raises(APIError) as error:      # no stub response = the service could not be reached
            PlaybookValidator.user(42)
        assert error.value.status_code == 503


class TestCreatePlaybook:
    def test_creator_comes_from_the_token(self, playbook, people, recorder):
        assert playbook.created_by == people["admin"].id
        assert recorder.actions() == ["PLAYBOOK_CREATED"]

    @pytest.mark.parametrize("missing", ["name", "description", "incident_category", "severity"])
    def test_required(self, people, playbook_body, missing):
        playbook_body[missing] = "  " if missing in ("name", "description") else None
        with pytest.raises(ValidationError):
            PlaybookService.create(playbook_body, actor(people["admin"]))

    def test_unknown_field(self, people, playbook_body):
        playbook_body["created_by"] = 99
        with pytest.raises(ValidationError, match="Unexpected field"):
            PlaybookService.create(playbook_body, actor(people["admin"]))

    @pytest.mark.parametrize("field,value", [("incident_category", "Ransomware"), ("severity", "Severe")])
    def test_enums(self, people, playbook_body, field, value):
        playbook_body[field] = value
        with pytest.raises(ValidationError, match="Allowed values"):
            PlaybookService.create(playbook_body, actor(people["admin"]))

    def test_name_length_boundary(self, people, playbook_body):
        assert PlaybookService.create(dict(playbook_body, name="n" * 150), actor(people["admin"]))
        with pytest.raises(ValidationError, match="at most 150"):
            PlaybookService.create(dict(playbook_body, name="n" * 151), actor(people["admin"]))

    def test_list_is_ordered_by_id(self, people, playbook_body):
        ids = [PlaybookService.create(dict(playbook_body, name=f"P{n}"), actor(people["admin"])).id for n in range(3)]
        assert [p['id'] for p in PlaybookService.list_all()] == ids

    @pytest.mark.parametrize("record_id", [0, 404, 2**63])
    def test_get_missing(self, app, record_id):
        with pytest.raises(NotFoundError):
            PlaybookService.get(record_id)


class TestActions:
    def test_new_action_is_pending_with_history(self, action, people, recorder):
        assert action.status == "Pending" and action.completion_date is None
        assert action.execution_history[0]["from_status"] is None
        assert action.execution_history[0]["to_status"] == "Pending"
        assert action.execution_history[0]["actor_id"] == people["lara"].id
        assert "ACTION_CREATED" in recorder.actions()

    def test_duplicate_step_number_conflicts(self, action, playbook, people):
        with pytest.raises(ConflictError, match="already exists"):
            PlaybookService.add_action(playbook.id, {"description": "Again", "step_number": 1}, actor(people["lara"]))

    def test_same_step_number_in_another_playbook_is_fine(self, action, people, playbook_body):
        other = PlaybookService.create(dict(playbook_body, name="Other"), actor(people["admin"]))
        assert PlaybookService.add_action(other.id, {"description": "x", "step_number": 1}, actor(people["lara"]))

    def test_action_on_missing_playbook(self, people):
        with pytest.raises(NotFoundError):
            PlaybookService.add_action(12, {"description": "x", "step_number": 1}, actor(people["lara"]))

    def test_cannot_assign_suspended_user(self, playbook, people):
        with pytest.raises(ValidationError, match="must be Active"):
            PlaybookService.add_action(playbook.id, {"description": "x", "step_number": 2,
                                                     "assigned_user_id": people["sami"].id}, actor(people["lara"]))
        assert ResponseAction.query.count() == 0

    def test_full_lifecycle(self, action, people):
        lara = actor(people["lara"])
        PlaybookService.update_action(action.id, {"assigned_user_id": people["lara"].id}, lara)
        PlaybookService.update_action(action.id, {"status": "In Progress"}, lara)
        done = PlaybookService.update_action(action.id, {"status": "Completed"}, lara)
        assert done.status == "Completed" and done.completion_date is not None
        assert [h["to_status"] for h in done.execution_history] == ["Pending", "Pending", "In Progress", "Completed"]

    def test_cannot_skip_a_step(self, action, people):
        PlaybookService.update_action(action.id, {"assigned_user_id": people["lara"].id}, actor(people["lara"]))
        with pytest.raises(ValidationError, match="Pending -> Completed"):
            PlaybookService.update_action(action.id, {"status": "Completed"}, actor(people["lara"]))

    def test_execution_needs_an_assignee(self, action, people):
        with pytest.raises(ValidationError, match="Assign a user"):
            PlaybookService.update_action(action.id, {"status": "In Progress"}, actor(people["lara"]))

    def test_completed_is_final(self, action, people):
        lara = actor(people["lara"])
        PlaybookService.update_action(action.id, {"status": "In Progress", "assigned_user_id": people["lara"].id}, lara)
        PlaybookService.update_action(action.id, {"status": "Completed"}, lara)
        with pytest.raises(ValidationError, match="cannot change"):
            PlaybookService.update_action(action.id, {"assigned_user_id": people["admin"].id}, lara)

    def test_invalid_status_value(self, action, people):
        with pytest.raises(ValidationError, match="Invalid status"):
            PlaybookService.update_action(action.id, {"status": "Done"}, actor(people["lara"]))

    def test_unknown_update_field(self, action, people):
        with pytest.raises(ValidationError, match="Unexpected field"):
            PlaybookService.update_action(action.id, {"completion_date": "2026-01-01"}, actor(people["lara"]))

    def test_missing_action(self, people):
        with pytest.raises(NotFoundError, match="Response action 9 not found"):
            PlaybookService.update_action(9, {"status": "In Progress"}, actor(people["lara"]))


class TestSafeDeletion:
    def test_history_is_archived_before_delete(self, action, playbook, people, recorder):
        PlaybookService.delete(playbook.id, actor(people["admin"]))
        actions = recorder.actions()
        assert actions.count("ACTION_HISTORY_ARCHIVED") == 1 and actions[-1] == "PLAYBOOK_DELETED"
        assert Playbook.query.count() == 0 and ResponseAction.query.count() == 0   # cascade

    def test_logs_down_keeps_the_playbook(self, action, playbook, people, recorder, monkeypatch):
        monkeypatch.setattr("services.playbooks.service.log_event", lambda *a, **k: False)
        with pytest.raises(APIError) as error:
            PlaybookService.delete(playbook.id, actor(people["admin"]))
        assert error.value.status_code == 503
        assert Playbook.query.count() == 1 and ResponseAction.query.count() == 1

    def test_delete_missing(self, people):
        with pytest.raises(NotFoundError):
            PlaybookService.delete(3, actor(people["admin"]))


class TestSprint2Optimization:
    def test_list_rows_match_to_dict(self, playbook, people, playbook_body):
        PlaybookService.create(dict(playbook_body, name="Second"), actor(people["admin"]))
        assert PlaybookService.list_all() == [p.to_dict() for p in Playbook.query.order_by(Playbook.id)]

    def test_get_with_actions_uses_one_query(self, action, playbook, app):
        from sqlalchemy import event
        from common.db import db
        playbook_id = playbook.id
        db.session.expunge_all()                       # nothing cached: measure a cold read
        statements = []
        listener = lambda *args: statements.append(args[2])
        event.listen(db.engine, "before_cursor_execute", listener)
        try:
            loaded = PlaybookService.get(playbook_id, with_actions=True)
            data = loaded.to_dict(include_actions=True)
        finally:
            event.remove(db.engine, "before_cursor_execute", listener)
        assert len(statements) == 1 and "JOIN" in statements[0]
        assert [a["step_number"] for a in data["actions"]] == [1]
