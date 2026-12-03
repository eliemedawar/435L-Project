"""Security Audit Logging Service. Run from the repo root: python -m services.logs.app"""
from common.app_factory import create_service_app, run_service
from common.db import db
from models.logs import ensure_indexes
from services.logs.routes import logs_bp

app = create_service_app("logs", logs_bp)
with app.app_context():
    ensure_indexes(db.engine)          # Sprint II indexes for databases created before them

if __name__ == "__main__":
    run_service(app)
