"""Builds every service's Flask app the same way.

    app = create_service_app("assets", assets_bp)
    if __name__ == "__main__":
        run_service(app)
"""
from flask import Flask, request

import models  # noqa: F401  (importing the package registers every table)
from common.config import SERVICE_PORTS, Config
from common.db import db
from common.errors import register_error_handlers
from common.health import register_health


def _create_tables():
    """Create missing tables only (never alters or drops). Placeholder tables, declared just so a
    foreign key can point at a teammate's table that is not merged yet, are never created."""
    tables = [t for t in db.metadata.sorted_tables if not t.info.get("placeholder")]
    db.metadata.create_all(bind=db.engine, tables=tables)


def _register_fault_injection(app):
    """Sprint II 500 demo. Only when FAULT_INJECTION=1 (never by default): a request with the header
    'X-Fault-Inject: 500' raises an unexpected error, to show the generic 500 handler at work."""
    @app.before_request
    def inject_fault():
        if request.headers.get("X-Fault-Inject") == "500":
            raise RuntimeError("Deliberate fault injected for the HTTP 500 demonstration")


def create_service_app(service_name, *blueprints, dependencies=()):
    """dependencies: the services this one cannot work without; GET /ready checks each of them."""
    app = Flask(service_name)
    app.config["SERVICE_NAME"] = service_name
    app.config["SQLALCHEMY_DATABASE_URI"] = Config.DATABASE_URL
    app.json.sort_keys = False

    db.init_app(app)
    register_error_handlers(app)
    register_health(app, dependencies)
    if Config.FAULT_INJECTION:
        _register_fault_injection(app)
    for blueprint in blueprints:
        app.register_blueprint(blueprint)

    with app.app_context():
        _create_tables()
    return app


def init_database():
    """Create all tables once, before several services start at the same time (used by run_all.py)."""
    app = Flask("init_database")
    app.config["SQLALCHEMY_DATABASE_URI"] = Config.DATABASE_URL
    db.init_app(app)
    with app.app_context():
        _create_tables()


def run_service(app):
    port = SERVICE_PORTS[app.config["SERVICE_NAME"]]
    if Config.DEBUG:
        # Flask's development server: auto-reload while coding. It closes every connection (no keep-alive).
        app.run(host=Config.HOST, port=port, debug=True, threaded=True)
        return
    # Sprint II optimization: Waitress, a production WSGI server with HTTP/1.1 keep-alive, so callers
    # (requests.Session in common/clients.py) reuse one TCP connection instead of opening one per call.
    # Several threads, so a service can still handle a request that calls back into itself (e.g. logs).
    from waitress import serve
    print(f" * {app.config['SERVICE_NAME']} service on http://{Config.HOST}:{port} (waitress)", flush=True)
    serve(app, host=Config.HOST, port=port, threads=8, ident="sidrms")
