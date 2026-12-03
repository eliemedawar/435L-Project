"""Profiling workload for the Incident Management service. Developed by: Elie Medawar.

    python services/incidents/profiling/run_profiles.py before|after

Incidents talks to four other services over HTTP (Assets and Users to validate, Logs and Notifications to
record). Those calls are part of what we measure, so they go to a real local HTTP server (a small stand-in
that answers like the real services) instead of being stubbed.

Workload per run (identical before and after): 30 incidents created, each assigned to an analyst, moved
Open -> Under Investigation -> Mitigated, given one investigation note and read back; plus 20 statistics
requests. That is about 330 service-to-service HTTP calls per run.
"""
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from flask import Flask, jsonify, request  # noqa: E402
from werkzeug.serving import WSGIRequestHandler, make_server  # noqa: E402

from common.profiling import run_all  # noqa: E402

ANALYST_ID, REPORTER_ID = 2, 3
# The stand-in services are served the way the real services are in each phase: "before" with Flask's
# development server (it closes every connection), "after" with Waitress (HTTP/1.1 keep-alive), as
# run_service() now does.
PHASE = sys.argv[1] if len(sys.argv) > 1 else "before"


def start_stand_in_services():
    """One local HTTP server that answers the four endpoints Incidents calls."""
    stand_in = Flask("stand_in")

    @stand_in.get("/internal/assets/<int:asset_id>")
    def asset(asset_id):
        return jsonify(status="success", data={"id": asset_id})

    @stand_in.get("/internal/users/<int:user_id>")
    def user(user_id):
        return jsonify(status="success", data={"id": user_id, "username": f"user{user_id}", "role": "analyst",
                                               "account_status": "Active"})

    @stand_in.post("/logs")
    @stand_in.post("/notifications")
    def accepted():
        request.get_json()                   # read the body like the real services do (unread input closes the connection)
        return jsonify(status="success"), 201

    if PHASE == "before":
        class Quiet(WSGIRequestHandler):
            def log_request(self, *args, **kwargs):
                pass

        server = make_server("127.0.0.1", 0, stand_in, threaded=True, request_handler=Quiet)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_port
    else:
        from waitress.server import create_server
        server = create_server(stand_in, host="127.0.0.1", port=0, threads=8)
        threading.Thread(target=server.run, daemon=True).start()
        port = server.effective_port
    url = f"http://127.0.0.1:{port}"
    for name in ("ASSETS", "USERS", "LOGS", "NOTIFICATIONS"):
        os.environ[f"{name}_URL"] = url
    return server


def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    from services.incidents.routes import incidents_bp
    Config.DATABASE_URL = f"sqlite:///{db_path.as_posix()}"
    return create_service_app("incidents", incidents_bp)


def seed(app):
    from common.db import db
    from models.assets import Asset
    from models.users import User
    people = [User(full_name=name.title(), username=name, email=f"{name}@corp.test", department="SOC", role=role,
                   password_hash="$2b$12$" + "x" * 53)
              for name, role in (("admin", "admin"), ("lara", "analyst"), ("rami", "user"))]
    db.session.add_all(people)
    db.session.flush()
    db.session.add(Asset(asset_name="Web Server", asset_type="Server", ip_address="10.0.0.10",
                         owner_id=people[0].id, department="IT", criticality="Critical"))
    db.session.commit()


def workload(client):
    from common.config import Config
    from common.testing import auth_header
    admin, analyst = auth_header("admin", 1, "admin"), auth_header("analyst", ANALYST_ID, "lara")
    reporter = auth_header("user", REPORTER_ID, "rami")
    body = {"title": "Phishing email", "description": "Employee clicked a link", "category": "Phishing",
            "severity": "High", "asset_id": 1}
    for _ in range(30):
        created = client.post("/incidents", json=body, headers=reporter)
        assert created.status_code == 201, created.get_json()
        incident = created.get_json()["data"]["id"]
        assert client.put(f"/incidents/{incident}/assign", json={"analyst_id": ANALYST_ID},
                          headers=admin).status_code == 200
        for status in ("Under Investigation", "Mitigated"):
            assert client.put(f"/incidents/{incident}/status", json={"status": status},
                              headers=analyst).status_code == 200
        assert client.post(f"/incidents/{incident}/notes", json={"content": "Isolated the host"},
                           headers=analyst).status_code == 201
        assert client.get(f"/incidents/{incident}", headers=analyst).status_code == 200
    service = {"X-Service-Key": Config.SERVICE_KEY}
    for _ in range(20):
        assert client.get("/internal/stats", headers=service).status_code == 200


if __name__ == "__main__":
    phase = PHASE
    start_stand_in_services()
    import common.clients
    from services.incidents.service import IncidentService
    run_all(service="incidents", phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[IncidentService.create, IncidentService.assign, IncidentService.update_status,
                          common.clients.fetch_service, common.clients.log_event],
            memory_target=IncidentService.create, results_dir=Path(__file__).parent / "results", timing_runs=3,
            description="30x (create, assign, 2 status changes, note, read) + 20x stats; ~330 HTTP calls to "
                        "stand-in Assets/Users/Logs/Notifications services")
