"""Logs table (security audit records). Owner: Elie Medawar."""
from sqlalchemy import event

from common.db import db, iso, utcnow
from common.enums import LOG_SEVERITIES


class Log(db.Model):
    __tablename__ = "logs"
    # Response fields, in order. Sprint II optimization: listings read these columns as plain rows.
    FIELDS = ("id", "user_id", "username", "action", "description", "severity", "related_service", "timestamp")

    id = db.Column(db.Integer, primary_key=True)
    # ON DELETE SET NULL: deleting a user must not delete (or block because of) their audit history.
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    username = db.Column(db.String(30))     # copy of the username at the time of the action, kept if the user is deleted
    action = db.Column(db.String(50), nullable=False, index=True)
    description = db.Column(db.String(500), nullable=False)
    # Indexed (Sprint II): the activity statistics group by severity and service.
    severity = db.Column(db.String(20), nullable=False, default="Information", index=True)
    related_service = db.Column(db.String(30), nullable=False, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    __table_args__ = (
        db.CheckConstraint(f"severity IN {LOG_SEVERITIES}", name="ck_logs_severity"),
    )

    @classmethod
    def columns(cls):
        return [getattr(cls, field) for field in cls.FIELDS]

    @classmethod
    def row_to_dict(cls, row):
        """Same output as to_dict(), from a plain row of columns() (no ORM object built)."""
        data = dict(zip(cls.FIELDS, row))
        data["timestamp"] = iso(data["timestamp"])
        return data

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "action": self.action,
            "description": self.description,
            "severity": self.severity,
            "related_service": self.related_service,
            "timestamp": iso(self.timestamp),
        }


def ensure_indexes(engine):
    """Add the Sprint II indexes to a database created before they existed (CREATE INDEX IF NOT EXISTS).
    New databases get them from create_all; this makes existing ones match without touching any record."""
    for index in Log.__table__.indexes:
        index.create(bind=engine, checkfirst=True)


@event.listens_for(Log, "before_update")
def _logs_are_immutable(mapper, connection, target):
    """Audit logs must never change after creation (only an admin may delete them)."""
    raise ValueError("Audit log records cannot be modified")
