"""Profiling workload for the Incident Response Playbooks service. Developed by: Zoulfikar Shokor.

    python services/playbooks/profiling/run_profiles.py before|after

Workload (identical before and after): 120 seeded playbooks across every incident category and severity,
each with 6 ordered response actions carrying a 3-event execution history (720 actions). One run sends,
through the real routes, service layer and SQLite database:
  - 30x GET /playbooks                 (analyst browsing the catalogue)
  - 120x GET /playbooks/<id>           (open each playbook with its actions and histories)
Only reads, so every repetition sees the same data. Audit-log and Users-service calls are stubbed so the
numbers measure this service, not the network. The database file is private to the run.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from common.profiling import run_all  # noqa: E402

PLAYBOOKS, STEPS = 120, 6
CATEGORIES = ("Malware", "Unauthorized Access", "Phishing", "Data Leakage", "Account Compromise",
              "Denial of Service", "Other")
SEVERITIES = ("Low", "Medium", "High", "Critical")


# Developed by: Zoulfikar Shokor
def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    import common.auth
    import services.playbooks.service as service
    from services.playbooks.routes import playbooks_bp
    for module in (service, common.auth):               # no network: audit logs are not part of this workload
        module.log_event = lambda *args, **kwargs: True
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    return create_service_app("playbooks", playbooks_bp)


# Developed by: Zoulfikar Shokor
def seed(app):
    import bcrypt
    from common.db import db
    from models.playbooks import Playbook, ResponseAction
    from models.users import User
    hashed = bcrypt.hashpw(b"Pr0filing!Pass", bcrypt.gensalt(4)).decode()
    db.session.add_all([User(full_name="Admin", username="admin", email="admin@corp.test", department="SOC",
                             role="admin", account_status="Active", password_hash=hashed),
                        User(full_name="Analyst", username="lara", email="lara@corp.test", department="SOC",
                             role="analyst", account_status="Active", password_hash=hashed)])
    db.session.commit()
    for n in range(PLAYBOOKS):
        playbook = Playbook(name=f"Playbook {n}", description="Contain, eradicate and recover. " * 5,
                            incident_category=CATEGORIES[n % 7], severity=SEVERITIES[n % 4], created_by=1)
        db.session.add(playbook)
        db.session.flush()
        for step in range(1, STEPS + 1):
            history = [dict(actor_id=2, at="2026-11-20T10:00:00Z", from_status=a, to_status=b, assigned_user_id=2,
                            completion_date=None) for a, b in ((None, "Pending"), ("Pending", "In Progress"),
                                                               ("In Progress", "Completed"))]
            db.session.add(ResponseAction(playbook_id=playbook.id, description=f"Step {step}: response task " * 3,
                                          step_number=step, status="Completed", assigned_user_id=2,
                                          execution_history=history))
    db.session.commit()


# Developed by: Zoulfikar Shokor
def workload(client):
    from common.testing import auth_header
    analyst = auth_header("analyst", 2, "lara")
    for _ in range(30):
        assert client.get("/playbooks", headers=analyst).status_code == 200
    for playbook_id in range(1, PLAYBOOKS + 1):
        assert client.get(f"/playbooks/{playbook_id}", headers=analyst).status_code == 200


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    import services.playbooks.routes as routes
    from models.playbooks import Playbook, ResponseAction
    from services.playbooks.service import PlaybookService
    run_all(service="playbooks", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[routes.list_all.__wrapped__, routes.get.__wrapped__, PlaybookService.get, Playbook.to_dict, ResponseAction.to_dict],
            memory_target=routes.list_all.__wrapped__, results_dir=Path(__file__).parent / "results", timing_runs=15,
            description=f"{PLAYBOOKS} playbooks x {STEPS} actions (3 history events each); "
                        f"30x GET /playbooks, {PLAYBOOKS}x GET /playbooks/<id>")
