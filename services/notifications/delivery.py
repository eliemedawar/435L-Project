"""E-mail delivery of Critical notifications and its status history (Sprint II enhancement).
Developed by: Zoulfikar Shokor.

    automatic  NotificationService.create() calls deliver_if_required(): a notification at or above
               EMAIL_ALERT_MIN_SEVERITY (default Critical) is e-mailed to its recipient right away.
               If the provider is down the notification is STILL created (in-app delivery never depends on
               the provider); the attempt is recorded as failed and can be retried.
    retry      POST /notifications/<id>/deliveries (admin) sends it again: 201 sent, 503 provider down.
    history    GET  /notifications/<id>/deliveries and GET /notifications/deliveries?status=failed.

Every attempt is a row in notification_deliveries and is audit-logged (EMAIL_DELIVERY_SENT / _FAILED).
"""
from common.clients import log_event
from common.db import db
from common.errors import APIError, ConflictError, ValidationError
from common.validators import reject_unknown_fields, validate_enum
from models.notification_deliveries import DELIVERY_STATUSES, NotificationDelivery
from models.users import User
from services.notifications.provider import EmailProvider, EmailSettings


class ProviderUnavailable(APIError):
    status_code = 503


class EmailDeliveryService:
    provider_class = EmailProvider

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def history(notification_id):
        return (NotificationDelivery.query.filter_by(notification_id=notification_id)
                .order_by(NotificationDelivery.attempt).all())

    # Developed by: Zoulfikar Shokor
    @classmethod
    def _attempt(cls, notification, actor_id):
        """Send once and record the attempt. Returns the NotificationDelivery row (already committed)."""
        recipient = db.session.get(User, notification.user_id).email
        previous = NotificationDelivery.query.filter_by(notification_id=notification.id).count()
        outcome = cls.provider_class(EmailSettings()).send(notification, recipient)
        delivery = NotificationDelivery(notification_id=notification.id, channel="email", recipient=recipient,
                                        status="sent" if outcome.sent else "failed", attempt=previous + 1,
                                        error=outcome.error, provider_message_id=outcome.message_id)
        db.session.add(delivery)
        db.session.commit()
        if outcome.sent:
            log_event(actor_id, "EMAIL_DELIVERY_SENT",
                      f"Notification {notification.id} e-mailed to its recipient (attempt {delivery.attempt})")
        else:
            log_event(actor_id, "EMAIL_DELIVERY_FAILED",
                      f"E-mail for notification {notification.id} failed (attempt {delivery.attempt}): "
                      f"{outcome.error}", severity="Warning")
        return delivery

    # Developed by: Zoulfikar Shokor
    @classmethod
    def deliver_if_required(cls, notification, actor_id=None):
        """Called after a notification is created. Returns the delivery summary for the API response."""
        settings = EmailSettings()
        if not settings.requires_email(notification.severity):
            return {"channel": "email", "status": "not_required",
                    "reason": f"only {settings.min_severity} and above are e-mailed"}
        if not settings.configured:
            return {"channel": "email", "status": "not_configured", "reason": "e-mail provider not configured"}
        return cls._attempt(notification, actor_id).to_dict()

    # Developed by: Zoulfikar Shokor
    @classmethod
    def retry(cls, notification, actor):
        settings = EmailSettings()
        if not settings.requires_email(notification.severity):
            raise ValidationError(f"Only {settings.min_severity} notifications and above are delivered by e-mail")
        if NotificationDelivery.query.filter_by(notification_id=notification.id, status="sent").first():
            raise ConflictError(f"Notification {notification.id} was already delivered by e-mail")
        if not settings.configured:
            raise ProviderUnavailable("E-mail provider is not configured on this server")
        delivery = cls._attempt(notification, actor["user_id"])
        if delivery.status == "failed":
            raise ProviderUnavailable(f"Notification provider unavailable: {delivery.error}. "
                                      f"The failed attempt {delivery.attempt} was recorded; try again later")
        return delivery

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def search(params):
        reject_unknown_fields(params, ("status",))
        query = NotificationDelivery.query
        if params.get("status"):
            query = query.filter_by(status=validate_enum(params["status"], DELIVERY_STATUSES, "status"))
        return query.order_by(NotificationDelivery.id.desc()).all()
