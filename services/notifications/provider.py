"""Third-party notification provider: e-mail over SMTP (Sprint II enhancement). Developed by: Zoulfikar Shokor.

Critical notifications are also sent as e-mail through an SMTP provider. In Docker Compose the provider is
MailHog (a local mock SMTP server with a web inbox at http://localhost:8025); any real SMTP relay works the
same way by changing the settings below.

All settings come from the environment (.env), never from code or the image:
    SMTP_HOST                 provider host; empty = e-mail channel not configured
    SMTP_PORT                 default 1025 (MailHog); 587 for a real relay with STARTTLS
    SMTP_USERNAME / SMTP_PASSWORD   optional credentials (login only when a username is set)
    SMTP_STARTTLS             1 = upgrade the connection with TLS before logging in (real providers)
    SMTP_FROM                 sender address
    SMTP_TIMEOUT              seconds before an unresponsive provider counts as failed (default 3)
    EMAIL_ALERT_MIN_SEVERITY  lowest severity sent by e-mail (default Critical)
"""
import os
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from common.enums import SEVERITIES


class EmailSettings:
    """Snapshot of the provider settings. repr() never shows the password."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, environ=None):
        env = os.environ if environ is None else environ
        self.host = env.get("SMTP_HOST", "").strip()
        self.port = int(env.get("SMTP_PORT") or 1025)
        self.username = env.get("SMTP_USERNAME", "").strip()
        self.password = env.get("SMTP_PASSWORD", "")
        self.starttls = env.get("SMTP_STARTTLS", "0") == "1"
        self.sender = env.get("SMTP_FROM", "").strip() or "SIDRMS Alerts <alerts@sidrms.local>"
        self.timeout = float(env.get("SMTP_TIMEOUT") or 3)
        self.min_severity = env.get("EMAIL_ALERT_MIN_SEVERITY", "Critical").strip() or "Critical"
        if self.min_severity not in SEVERITIES:
            raise ValueError(f"EMAIL_ALERT_MIN_SEVERITY must be one of {', '.join(SEVERITIES)}")

    @property
    def configured(self):
        return bool(self.host)

    # Developed by: Zoulfikar Shokor
    def requires_email(self, severity):
        return SEVERITIES.index(severity) >= SEVERITIES.index(self.min_severity)

    def __repr__(self):
        return (f"EmailSettings(host={self.host!r}, port={self.port}, username={self.username!r}, "
                f"password={'***' if self.password else ''!r}, starttls={self.starttls})")


class DeliveryOutcome:
    # Developed by: Zoulfikar Shokor
    def __init__(self, sent, error=None, message_id=None):
        self.sent, self.error, self.message_id = sent, error, message_id


class EmailProvider:
    """Sends one e-mail. Never raises: every provider problem becomes a failed DeliveryOutcome with a short,
    safe reason (no host names, file paths or credentials, which exception texts can contain)."""

    smtp_class = smtplib.SMTP          # replaced by a fake in tests

    # Developed by: Zoulfikar Shokor
    def __init__(self, settings=None):
        self.settings = settings or EmailSettings()

    # Developed by: Zoulfikar Shokor
    def build_message(self, notification, recipient):
        message = EmailMessage()
        message["Subject"] = f"[SIDRMS {notification.severity}] {notification.title}"
        message["From"] = self.settings.sender
        message["To"] = recipient
        message["Message-ID"] = make_msgid(idstring=f"notification-{notification.id}", domain="sidrms.local")
        message["X-SIDRMS-Notification-Id"] = str(notification.id)
        message.set_content(
            f"{notification.message}\n\n"
            f"Type: {notification.notification_type}\nSeverity: {notification.severity}\n"
            f"Notification #{notification.id}. Sign in to SIDRMS to view and acknowledge it.\n")
        return message

    # Developed by: Zoulfikar Shokor
    def send(self, notification, recipient):
        settings = self.settings
        if not settings.configured:
            return DeliveryOutcome(False, "e-mail provider not configured")
        message = self.build_message(notification, recipient)
        try:
            with self.smtp_class(settings.host, settings.port, timeout=settings.timeout) as smtp:
                if settings.starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if settings.username:
                    smtp.login(settings.username, settings.password)
                smtp.send_message(message)
            return DeliveryOutcome(True, message_id=message["Message-ID"])
        except smtplib.SMTPAuthenticationError:
            return DeliveryOutcome(False, "provider rejected the SMTP credentials")
        except smtplib.SMTPRecipientsRefused:
            return DeliveryOutcome(False, "provider refused the recipient address")
        except (socket.timeout, TimeoutError):
            return DeliveryOutcome(False, "provider did not answer in time (timeout)")
        except (OSError, smtplib.SMTPException) as error:
            return DeliveryOutcome(False, f"provider unreachable or refused the message ({type(error).__name__})")
