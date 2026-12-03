"""Tests for the third-party notification provider (e-mail of Critical notifications).
Developed by: Zoulfikar Shokor.

FakeSMTP stands in for smtplib.SMTP: it records what would be sent, or fails the way a real provider can
(connection refused, timeout, bad credentials, refused recipient)."""
import smtplib

import pytest

from common.testing import auth_header
from models.notification_deliveries import NotificationDelivery
from services.notifications.provider import EmailSettings
from services.notifications.service import NotificationService
from services.notifications.tests.conftest import actor

SECRET = "pr0vider-s3cret"


class FakeSMTP:
    """Records sessions. Class attribute `mode` decides how the next connection behaves."""
    mode = "ok"
    sessions = []

    # Developed by: Zoulfikar Shokor
    def __init__(self, host, port, timeout):
        if FakeSMTP.mode == "refuse":
            raise ConnectionRefusedError(111, f"Connection refused by {host}:{port}")
        if FakeSMTP.mode == "timeout":
            raise TimeoutError("timed out")
        self.record = {"host": host, "port": port, "timeout": timeout, "steps": [], "messages": []}
        FakeSMTP.sessions.append(self.record)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.record["steps"].append("starttls")

    def login(self, username, password):
        self.record["steps"].append(("login", username, password))
        if FakeSMTP.mode == "auth":
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 bad credentials for " + password.encode())

    def send_message(self, message):
        if FakeSMTP.mode == "recipient":
            raise smtplib.SMTPRecipientsRefused({message["To"]: (550, b"no such user")})
        self.record["messages"].append(message)


# Developed by: Zoulfikar Shokor
@pytest.fixture
def provider(monkeypatch):
    """A configured provider (as compose configures MailHog), backed by FakeSMTP."""
    monkeypatch.setenv("SMTP_HOST", "mail.provider.test")
    monkeypatch.setenv("SMTP_PORT", "2525")
    monkeypatch.setenv("SMTP_USERNAME", "sidrms-alerts")
    monkeypatch.setenv("SMTP_PASSWORD", SECRET)
    monkeypatch.setattr("services.notifications.provider.EmailProvider.smtp_class", FakeSMTP)
    FakeSMTP.mode, FakeSMTP.sessions = "ok", []
    return FakeSMTP


# Developed by: Zoulfikar Shokor
@pytest.fixture
def critical(body):
    return dict(body, severity="Critical", notification_type="Security Alert", title="Ransomware on FS-01")


# Developed by: Zoulfikar Shokor
def admin_headers(people):
    return auth_header("admin", people["admin"].id, "admin")


class TestAutomaticDelivery:
    def test_below_threshold_is_not_emailed(self, client, people, body, provider):
        data = client.post("/notifications", json=body, headers=admin_headers(people)).get_json()["data"]
        assert data["email_delivery"]["status"] == "not_required" and provider.sessions == []

    def test_not_configured_provider(self, client, people, critical):
        data = client.post("/notifications", json=critical, headers=admin_headers(people)).get_json()["data"]
        assert data["email_delivery"] == {"channel": "email", "status": "not_configured",
                                          "reason": "e-mail provider not configured"}

    def test_critical_is_emailed(self, client, people, critical, provider, recorder):
        response = client.post("/notifications", json=critical, headers=admin_headers(people))
        delivery = response.get_json()["data"]["email_delivery"]
        assert response.status_code == 201
        assert delivery["status"] == "sent" and delivery["attempt"] == 1 and delivery["error"] is None
        assert delivery["recipient"] == "rami@corp.test" and delivery["provider_message_id"].startswith("<")
        session = provider.sessions[0]
        assert (session["host"], session["port"], session["timeout"]) == ("mail.provider.test", 2525, 3.0)
        assert session["steps"] == [("login", "sidrms-alerts", SECRET)]
        message = session["messages"][0]
        assert message["To"] == "rami@corp.test" and message["Subject"] == "[SIDRMS Critical] Ransomware on FS-01"
        assert message["X-SIDRMS-Notification-Id"] == str(response.get_json()["data"]["id"])
        assert "EMAIL_DELIVERY_SENT" in recorder.actions()

    def test_service_created_alerts_are_emailed_too(self, people, critical, provider):
        service = {"user_id": None, "username": "internal-service", "role": "service"}
        notification = NotificationService.create(critical, service)
        assert notification.email_delivery["status"] == "sent"

    def test_starttls_before_login(self, people, critical, provider, monkeypatch):
        monkeypatch.setenv("SMTP_STARTTLS", "1")
        NotificationService.create(critical, actor(people["admin"]))
        assert provider.sessions[0]["steps"][0] == "starttls"

    def test_no_login_without_username(self, people, critical, provider, monkeypatch):
        monkeypatch.setenv("SMTP_USERNAME", "")
        NotificationService.create(critical, actor(people["admin"]))
        assert provider.sessions[0]["steps"] == []

    def test_threshold_is_configurable(self, people, body, provider, monkeypatch):
        monkeypatch.setenv("EMAIL_ALERT_MIN_SEVERITY", "High")
        assert NotificationService.create(body, actor(people["admin"])).email_delivery["status"] == "sent"

    def test_invalid_threshold(self, monkeypatch):
        monkeypatch.setenv("EMAIL_ALERT_MIN_SEVERITY", "Severe")
        with pytest.raises(ValueError):
            EmailSettings()


class TestProviderFailures:
    @pytest.mark.parametrize("mode,reason", [
        ("refuse", "provider unreachable or refused the message (ConnectionRefusedError)"),
        ("timeout", "provider did not answer in time (timeout)"),
        ("auth", "provider rejected the SMTP credentials"),
        ("recipient", "provider refused the recipient address")])
    def test_failure_is_recorded_and_notification_still_created(self, client, people, critical, provider,
                                                                 recorder, mode, reason):
        provider.mode = mode
        response = client.post("/notifications", json=critical, headers=admin_headers(people))
        data = response.get_json()["data"]
        assert response.status_code == 201 and data["status"] == "Unread"      # in-app delivery unaffected
        assert data["email_delivery"]["status"] == "failed" and data["email_delivery"]["error"] == reason
        assert recorder.logs[-1]["action"] == "EMAIL_DELIVERY_FAILED" and recorder.logs[-1]["severity"] == "Warning"

    def test_errors_never_leak_host_or_secret(self, people, critical, provider):
        for mode in ("refuse", "auth"):
            provider.mode = mode
            error = NotificationService.create(critical, actor(people["admin"])).email_delivery["error"]
            assert "mail.provider.test" not in error and SECRET not in error

    def test_settings_repr_hides_password(self, provider):
        assert SECRET not in repr(EmailSettings()) and "***" in repr(EmailSettings())


class TestRetryAndHistory:
    @pytest.fixture
    def failed(self, people, critical, provider):
        provider.mode = "refuse"
        notification = NotificationService.create(critical, actor(people["admin"]))
        provider.mode = "ok"
        return notification

    def test_retry_after_provider_recovers(self, client, failed, people, provider):
        response = client.post(f"/notifications/{failed.id}/deliveries", headers=admin_headers(people))
        assert response.status_code == 201 and response.get_json()["data"]["attempt"] == 2
        history = client.get(f"/notifications/{failed.id}/deliveries",
                             headers=auth_header("auditor", people["audrey"].id)).get_json()["data"]
        assert [d["status"] for d in history["deliveries"]] == ["failed", "sent"]

    def test_retry_while_provider_down_is_503_and_recorded(self, client, failed, people, provider):
        provider.mode = "refuse"
        response = client.post(f"/notifications/{failed.id}/deliveries", headers=admin_headers(people))
        assert response.status_code == 503
        assert response.get_json()["message"].startswith("Notification provider unavailable")
        assert NotificationDelivery.query.filter_by(notification_id=failed.id).count() == 2

    def test_already_delivered_is_409(self, client, people, critical, provider):
        sent = NotificationService.create(critical, actor(people["admin"]))
        assert client.post(f"/notifications/{sent.id}/deliveries", headers=admin_headers(people)).status_code == 409

    def test_non_critical_retry_is_400(self, client, people, body, provider):
        low = NotificationService.create(body, actor(people["admin"]))
        assert client.post(f"/notifications/{low.id}/deliveries", headers=admin_headers(people)).status_code == 400

    def test_unconfigured_retry_is_503(self, client, failed, people, monkeypatch):
        monkeypatch.delenv("SMTP_HOST")
        response = client.post(f"/notifications/{failed.id}/deliveries", headers=admin_headers(people))
        assert response.status_code == 503 and "not configured" in response.get_json()["message"]

    def test_unknown_notification_404(self, client, people, provider):
        assert client.post("/notifications/999/deliveries", headers=admin_headers(people)).status_code == 404
        assert client.get("/notifications/999/deliveries", headers=admin_headers(people)).status_code == 404

    @pytest.mark.parametrize("who", ["lara", "rami", "audrey"])
    def test_only_admin_may_retry(self, client, failed, people, who):
        user = people[who]
        response = client.post(f"/notifications/{failed.id}/deliveries",
                               headers=auth_header(user.role, user.id, user.username))
        assert response.status_code == 403

    def test_history_needs_a_token(self, client, failed):
        assert client.get(f"/notifications/{failed.id}/deliveries").status_code == 401

    def test_failed_deliveries_list(self, client, failed, people):
        data = client.get("/notifications/deliveries?status=failed", headers=admin_headers(people)).get_json()["data"]
        assert data["count"] == 1 and data["deliveries"][0]["notification_id"] == failed.id

    def test_failed_deliveries_list_bad_status(self, client, people):
        assert client.get("/notifications/deliveries?status=lost", headers=admin_headers(people)).status_code == 400

    def test_deleting_a_notification_removes_its_deliveries(self, failed, people):
        NotificationService.delete(failed.id, actor(people["admin"]))
        assert NotificationDelivery.query.count() == 0
