"""Profiling workload for the Security Reports service. Developed by: Zoulfikar Shokor.

    python services/reports/profiling/run_profiles.py before|after

Reports has no tables: every report is built from the other services' GET /internal/stats over HTTP, so
those calls are the core of what we measure. Nothing is stubbed: the six REAL source services (Users,
Assets, Incidents, Threats, Logs, Vulnerabilities) are started from their own code as six separate
processes on local ports with Waitress (as run_service() serves them in deployment) and share one private
SQLite database seeded with the team's laboratory data (database/seed.py). The Reports app runs through the
Flask test client in the profiling process, so cProfile measures Reports' own work and its waiting time.

Workload per run (identical before and after): 20 rounds of the six reports as an auditor
(summary, incidents, activity, assets, threats, vulnerabilities) = 120 report requests and
180 service-to-service HTTP calls (the summary alone calls four services).
"""
import os
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from common.profiling import run_all  # noqa: E402

REPORTS = ("summary", "incidents", "activity", "assets", "threats", "vulnerabilities")
ROUNDS = 20
SOURCES = {  # service -> (module with its blueprint, blueprint name)
    "users": ("services.users.routes", "users_bp"),
    "assets": ("services.assets.routes", "assets_bp"),
    "incidents": ("services.incidents.routes", "incidents_bp"),
    "threats": ("services.threats.routes", "threats_bp"),
    "logs": ("services.logs.routes", "logs_bp"),
    "vulnerabilities": ("services.vulnerabilities.routes", "vulnerabilities_bp"),
}


# Developed by: Zoulfikar Shokor
def _free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


# Developed by: Zoulfikar Shokor
def start_source_services(db_path):
    """Start the six real source services as separate processes (one per service, as in deployment, so they
    do not share Reports' interpreter lock), served by Waitress on free local ports; point Reports at them."""
    import atexit
    import subprocess
    import urllib.request
    processes = []
    for name, (module_name, blueprint) in SOURCES.items():
        port = _free_port()
        code = (f"from common.app_factory import create_service_app; from waitress import serve; "
                f"from {module_name} import {blueprint}; "
                f"serve(create_service_app('{name}', {blueprint}), host='127.0.0.1', port={port}, threads=8, "
                f"ident='sidrms', _quiet=True)")
        env = dict(os.environ, DATABASE_URL=f"sqlite:///{db_path.as_posix()}")
        processes.append(subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=env))
        os.environ[f"{name.upper()}_URL"] = f"http://127.0.0.1:{port}"
    atexit.register(lambda: [process.terminate() for process in processes])
    for name in SOURCES:                                  # wait until every source answers /health
        for _ in range(100):
            try:
                urllib.request.urlopen(f"{os.environ[name.upper() + '_URL']}/health", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError(f"{name} did not start")


# Developed by: Zoulfikar Shokor
def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    from services.reports.routes_a import reports_a_bp
    from services.reports.routes_b import reports_b_bp
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    app = create_service_app("reports", reports_a_bp, reports_b_bp)   # creates every table in the private file
    start_source_services(db_path)
    return app


# Developed by: Zoulfikar Shokor
def seed(app):
    from database.seed import seed as seed_laboratory_data
    seed_laboratory_data(ROOT / ".local" / "profiling" / "reports" / "seed-credentials.json")


# Developed by: Zoulfikar Shokor
def workload(client):
    from common.testing import auth_header
    auditor = auth_header("auditor", 4, "nadia")
    for _ in range(ROUNDS):
        for report in REPORTS:
            response = client.get(f"/reports/{report}", headers=auditor)
            assert response.status_code == 200, (report, response.get_json())
            assert "unavailable_sources" not in response.get_json()["data"], report


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "before"
    import common.clients as clients
    import services.reports.routes_a as routes_a
    import services.reports.routes_b as routes_b
    targets = [routes_a.ReportBuilder.collect, routes_a.security_summary_report.__wrapped__,
               routes_b.assets.__wrapped__, clients.fetch_service]
    run_all(service="reports", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=targets, memory_target=routes_a.security_summary_report.__wrapped__,
            results_dir=Path(__file__).parent / "results", timing_runs=15,
            description=f"{ROUNDS} rounds x 6 reports (summary, incidents, activity, assets, threats, "
                        f"vulnerabilities) against the six real source services over HTTP (Waitress)")
