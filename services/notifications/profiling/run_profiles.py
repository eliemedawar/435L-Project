"""Profiling workload for the Notification and Alert Management service. Developed by: Zoulfikar Shokor.

    python services/notifications/profiling/run_profiles.py before|after

Workload (identical before and after): 60 seeded users with 50 notifications each (3,000 rows, mixed
types/severities/statuses). One run sends, through the real routes, service layer and SQLite database:
  - 60x GET /notifications/user/<id>              (each user reads their own inbox, newest first)
  - 60x GET /notifications/user/<id>?status=Unread (unread badge / filter)
  - 20x GET /notifications/search?severity=Critical (admin dashboard)
  - 60x GET /notifications/<id>                   (open one notification)
Only reads, so every repetition sees the same data. Audit-log calls are stubbed so the numbers measure
this service, not the network. The database file is private to the run (never database/sidrms.db).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from common.profiling import run_all  # noqa: E402

USERS, PER_USER = 60, 50
PHASE = sys.argv[1] if len(sys.argv) > 1 else "before"
TYPES = ("Incident Assignment", "Security Alert", "System Notification", "Threat Alert", "Vulnerability Alert")
SEVERITIES = ("Low", "Medium", "High", "Critical")


# Developed by: Zoulfikar Shokor
def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    import common.auth
    import services.notifications.service as service
    from services.notifications.routes import notifications_bp
    for module in (service, common.auth):               # no network: audit logs are not part of this workload
        module.log_event = lambda *args, **kwargs: True
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    app = create_service_app("notifications", notifications_bp)
    if PHASE == "after":                                 # the optimized service creates its indexes at start-up
        from services.notifications.indexes import ensure_indexes
        with app.app_context():
            ensure_indexes()
    return app


# Developed by: Zoulfikar Shokor
def seed(app):
    import bcrypt
    from common.db import db
    from models.notifications import Notification
    from models.users import User
    shared_hash = bcrypt.hashpw(b"Pr0filing!Pass", bcrypt.gensalt(4)).decode()
    db.session.add_all(User(full_name=f"Employee {n}", username=f"user{n:03}", email=f"user{n:03}@corp.test",
                            department="SOC", role=("user", "analyst")[n % 2], account_status="Active",
                            password_hash=shared_hash) for n in range(1, USERS + 1))
    db.session.commit()
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    rows = []
    for n in range(USERS * PER_USER):
        # Interleave users so a user's rows are spread through the table, as they are in real use.
        rows.append(Notification(user_id=n % USERS + 1, title=f"Alert {n}", message="Profiling notification " * 4,
                                 notification_type=TYPES[n % 5], severity=SEVERITIES[(n // 3) % 4],
                                 status=("Unread", "Read")[n % 3 == 0], created_at=start + timedelta(minutes=n)))
    db.session.add_all(rows)
    db.session.commit()


# Developed by: Zoulfikar Shokor
def workload(client):
    from common.testing import auth_header
    admin = auth_header("admin", 1, "user001")
    for user_id in range(1, USERS + 1):
        own = auth_header("user", user_id, f"user{user_id:03}")
        assert client.get(f"/notifications/user/{user_id}", headers=own).status_code == 200
        assert client.get(f"/notifications/user/{user_id}?status=Unread", headers=own).status_code == 200
        assert client.get(f"/notifications/{user_id * 40}", headers=admin).status_code == 200
    for _ in range(20):
        assert client.get("/notifications/search?severity=Critical", headers=admin).status_code == 200


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    from models.notifications import Notification
    from services.notifications.service import NotificationService
    import services.notifications.routes as routes
    run_all(service="notifications", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[NotificationService.for_user, NotificationService.search, routes._list_response,
                          Notification.to_dict] + ([NotificationService._rows] if PHASE == "after" else []),
            memory_target=NotificationService.for_user, results_dir=Path(__file__).parent / "results", timing_runs=15,
            description=f"{USERS} users x {PER_USER} notifications; 60x inbox, 60x unread inbox, "
                        f"60x single notification, 20x search severity=Critical")
