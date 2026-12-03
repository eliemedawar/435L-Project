"""Users and Identity Management Service. Run from the repo root: python -m services.users.app"""
from common.app_factory import create_service_app, run_service
from common.db import db
from models.users import ensure_columns
from services.users.routes import users_bp

app = create_service_app("users", users_bp)
with app.app_context():
    ensure_columns(db.engine)          # Sprint II MFA columns for databases created before them

if __name__ == "__main__":
    run_service(app)
