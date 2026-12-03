"""Notification and Alert Management Service. Run from the repo root: python -m services.notifications.app"""
from common.app_factory import create_service_app, run_service
from services.notifications.indexes import ensure_indexes
from services.notifications.routes import notifications_bp
from services.notifications.routes_delivery import deliveries_bp

# Sprint II (Zoulfikar Shokor): e-mail delivery endpoints of the third-party notification provider.
app = create_service_app("notifications", notifications_bp, deliveries_bp)
with app.app_context():
    ensure_indexes()   # Sprint II (Zoulfikar Shokor): query-plan indexes, added in place, safe to repeat

if __name__ == "__main__":
    run_service(app)
