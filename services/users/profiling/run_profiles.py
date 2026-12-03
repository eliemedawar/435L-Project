"""Profiling workload for the Users service. Developed by: Elie Medawar.

    python services/users/profiling/run_profiles.py before|after

Workload (identical before and after): 300 seeded accounts; 40 statistics requests (GET /internal/stats),
40 full listings (GET /users as admin) and 120 single-user lookups (GET /users/<username>), all through
the real routes, service layer and SQLite database. Audit-log calls are stubbed so the numbers measure
this service, not the network. Login is profiled separately in login_cost() because bcrypt is meant to be slow.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import bcrypt  # noqa: E402

from common.profiling import run_all  # noqa: E402

ROLES = ("user", "analyst", "auditor", "admin")
STATUSES = ("Active", "Active", "Active", "Inactive", "Suspended")
SEEDED = 300


def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    import common.auth
    import services.users.service as service
    from services.users.routes import users_bp
    for module in (service, common.auth):               # no network: audit logs are not part of this workload
        module.log_event = lambda *args, **kwargs: True
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    return create_service_app("users", users_bp)


def seed(app):
    from common.db import db
    from models.users import User
    shared_hash = bcrypt.hashpw(b"Pr0filing!Pass", bcrypt.gensalt()).decode()
    db.session.add_all(User(full_name=f"Employee {n}", username=f"user{n:03}", email=f"user{n:03}@corp.test",
                            department=("IT", "Finance", "HR", "SOC")[n % 4], role=ROLES[n % 4],
                            account_status=STATUSES[n % 5], password_hash=shared_hash) for n in range(SEEDED))
    db.session.commit()


def workload(client):
    from common.config import Config
    from common.testing import auth_header
    service = {"X-Service-Key": Config.SERVICE_KEY}
    admin = auth_header("admin", 4, "user003")
    for _ in range(40):
        assert client.get("/internal/stats", headers=service).status_code == 200
        assert client.get("/users", headers=admin).status_code == 200
    for n in range(120):
        assert client.get(f"/users/user{n:03}", headers=admin).status_code == 200


def login_cost():
    """bcrypt.checkpw at the cost factor the service uses: the reason login is excluded above."""
    hashed = bcrypt.hashpw(b"Pr0filing!Pass", bcrypt.gensalt())
    started = time.perf_counter()
    for _ in range(5):
        bcrypt.checkpw(b"Pr0filing!Pass", hashed)
    return (time.perf_counter() - started) / 5


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    from models.users import User
    from services.users.service import UserService
    run_all(service="users", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[UserService.stats, UserService.list_all, UserService.get_by_username, User.to_dict],
            memory_target=UserService.list_all, results_dir=Path(__file__).parent / "results",
            description=f"{SEEDED} users; 40x GET /internal/stats, 40x GET /users, 120x GET /users/<username>")
    print(f"bcrypt login check: {login_cost() * 1000:.0f} ms per password verification (cost factor 12)")
