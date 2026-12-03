"""Profiling workload for the Audit Logging service. Developed by: Elie Medawar.

    python services/logs/profiling/run_profiles.py before|after

Workload (identical before and after): 20,000 seeded audit records spread over 60 days and 20 users;
30 statistics requests (GET /internal/stats, used by the activity report), 30 single-day searches,
30 one-week range searches and 30 per-user listings, through the real routes, service and SQLite database.
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from common.profiling import run_all  # noqa: E402

RECORDS = 20_000
ACTIONS = ("LOGIN_SUCCESS", "LOGIN_FAILED", "USER_CREATED", "INCIDENT_CREATED", "INCIDENT_ASSIGNED",
           "INCIDENT_STATUS_CHANGED", "UNAUTHORIZED_ACCESS", "NOTIFICATION_READ", "ASSET_CREATED", "LOG_DELETED")
SEVERITIES = ("Information", "Information", "Information", "Warning", "Error", "Critical")
SERVICES = ("users", "incidents", "assets", "notifications", "logs")
END = datetime(2026, 11, 30, 23, 0)


def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    import common.auth
    import services.logs.service as service
    from services.logs.routes import logs_bp
    for module in (service, common.auth):
        module.log_event = lambda *args, **kwargs: True
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    return create_service_app("logs", logs_bp)


def seed(app):
    from common.db import db
    from models.logs import Log
    from models.users import User
    users = [User(full_name=f"Employee {n}", username=f"user{n:02}", email=f"user{n:02}@corp.test", department="IT",
                  role="user", password_hash="$2b$12$" + "x" * 53) for n in range(20)]
    db.session.add_all(users)
    db.session.flush()
    rng = random.Random(435)                                   # same data on every run
    rows = []
    for _ in range(RECORDS):
        user = rng.choice(users)
        rows.append(dict(user_id=user.id, username=user.username, action=rng.choice(ACTIONS),
                         description="Synthetic audit record for profiling", severity=rng.choice(SEVERITIES),
                         related_service=rng.choice(SERVICES),
                         timestamp=END - timedelta(minutes=rng.randrange(60 * 24 * 60))))
    db.session.execute(Log.__table__.insert(), rows)           # bulk insert: seeding is not what we measure
    db.session.commit()


def workload(client):
    from common.config import Config
    from common.testing import auth_header
    service = {"X-Service-Key": Config.SERVICE_KEY}
    auditor = auth_header("auditor", 1, "user00")
    for n in range(30):
        day = (END - timedelta(days=n)).date()
        assert client.get("/internal/stats", headers=service).status_code == 200
        assert client.get(f"/logs/search?date={day}", headers=auditor).status_code == 200
        assert client.get(f"/logs/search?date_from={day - timedelta(days=6)}&date_to={day}",
                          headers=auditor).status_code == 200
        assert client.get(f"/logs/user/{n % 20 + 1}", headers=auditor).status_code == 200


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    from models.logs import Log
    from services.logs.service import LogService
    run_all(service="logs", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[LogService.stats, LogService.search, LogService.by_user, Log.to_dict],
            memory_target=LogService.search, results_dir=Path(__file__).parent / "results", timing_runs=3,
            description=f"{RECORDS:,} records; 30x stats, 30x one-day search, 30x 7-day range search, 30x logs by user")
