"""Delivery attempts of notifications through a third-party provider (Sprint II enhancement).
Developed by: Zoulfikar Shokor.

A new table (created automatically like every other table; no existing table is altered). Each row is one
attempt, so the history of a notification's e-mail delivery (failed, retried, sent) is kept.
"""
from common.db import db, iso, utcnow

DELIVERY_STATUSES = ("sent", "failed")


class NotificationDelivery(db.Model):
    __tablename__ = "notification_deliveries"

    id = db.Column(db.Integer, primary_key=True)
    notification_id = db.Column(db.Integer, db.ForeignKey("notifications.id", ondelete="CASCADE"),
                                nullable=False, index=True)
    channel = db.Column(db.String(20), nullable=False, default="email")
    recipient = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(10), nullable=False, index=True)
    attempt = db.Column(db.Integer, nullable=False)
    error = db.Column(db.String(200))                  # short, safe reason: never hosts, paths or credentials
    provider_message_id = db.Column(db.String(200))    # Message-ID of the e-mail handed to the provider
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        db.CheckConstraint(f"status IN {DELIVERY_STATUSES}", name="ck_notification_deliveries_status"),
        db.CheckConstraint("attempt > 0", name="ck_notification_deliveries_attempt"),
    )

    # Developed by: Zoulfikar Shokor
    def to_dict(self):
        return {"id": self.id, "notification_id": self.notification_id, "channel": self.channel,
                "recipient": self.recipient, "status": self.status, "attempt": self.attempt, "error": self.error,
                "provider_message_id": self.provider_message_id, "attempted_at": iso(self.created_at)}
