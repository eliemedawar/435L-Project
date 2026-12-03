"""Health and readiness checks for every service (Sprint II enhancement). Owner: Elie Medawar.

GET /health  liveness: the process is up and answering (always 200 while it runs).
GET /ready   readiness: the database and every required service answer. 200 when all are up,
             503 when any is down, with one entry per dependency so an operator sees which one failed.

Both are unauthenticated on purpose (load balancers, Docker and Kubernetes probes call them) and
return only status, timings and service names: no versions, paths, credentials or data.

A service lists the services it cannot work without:
    create_service_app("incidents", incidents_bp, dependencies=("users", "assets", "logs"))
"""
import time

import requests
from flask import current_app, jsonify
from sqlalchemy import text

from common.config import service_url
from common.db import db

STARTED_AT = time.time()
CHECK_TIMEOUT = 1.5   # seconds per dependency, so /ready answers quickly even when something hangs


def _check_database():
    started = time.perf_counter()
    try:
        # Read the schema, not just "SELECT 1": that needs a shared lock on the database file, so a locked,
        # missing or unreadable database is reported as down (SELECT 1 succeeds without touching the file).
        db.session.execute(text("SELECT count(*) FROM sqlite_master" if db.engine.dialect.name == "sqlite"
                                else "SELECT 1"))
        return {"status": "up", "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
    except Exception:   # never echo the driver's error text: it can contain file paths
        db.session.rollback()
        return {"status": "down", "error": "database unreachable"}


def _check_service(name):
    started = time.perf_counter()
    try:
        response = requests.get(f"{service_url(name)}/health", timeout=CHECK_TIMEOUT)
        status = "up" if response.status_code == 200 else "down"
        result = {"status": status, "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
        if status == "down":
            result["error"] = f"health returned HTTP {response.status_code}"
        return result
    except requests.RequestException:
        return {"status": "down", "error": "not reachable"}


def register_health(app, dependencies=()):
    # Developed by: Elie Medawar
    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "up", "service": app.config["SERVICE_NAME"],
                        "uptime_seconds": round(time.time() - STARTED_AT, 1)}), 200

    # Developed by: Elie Medawar
    @app.route("/ready", methods=["GET"])
    def ready():
        checks = {"database": _check_database()}
        for name in dependencies:
            checks[name] = _check_service(name)
        down = sorted(name for name, check in checks.items() if check["status"] != "up")
        body = {"status": "ready" if not down else "not ready", "service": current_app.config["SERVICE_NAME"],
                "checks": checks}
        if down:
            body["message"] = f"Service unavailable: {', '.join(down)} down"
        return jsonify(body), 200 if not down else 503

    app.config["HEALTH_DEPENDENCIES"] = tuple(dependencies)
