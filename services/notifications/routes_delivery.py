"""Delivery status endpoints for the third-party notification provider (Sprint II enhancement).
Developed by: Zoulfikar Shokor."""
from flask import Blueprint, g, request

from common.auth import require_auth
from common.errors import success
from common.roles import ADMIN, AUDITOR
from services.notifications.delivery import EmailDeliveryService
from services.notifications.service import NotificationService

deliveries_bp = Blueprint("notification_deliveries", __name__)


# Developed by: Zoulfikar Shokor
@deliveries_bp.route("/notifications/<int:notification_id>/deliveries", methods=["GET"])
@require_auth(roles=[ADMIN, AUDITOR])
def delivery_history(notification_id):
    NotificationService.get(notification_id)                       # 404 for an unknown notification
    attempts = EmailDeliveryService.history(notification_id)
    return success({"notification_id": notification_id, "count": len(attempts),
                    "deliveries": [a.to_dict() for a in attempts]},
                   f"{len(attempts)} delivery attempt(s) for notification {notification_id}")


# Developed by: Zoulfikar Shokor
@deliveries_bp.route("/notifications/<int:notification_id>/deliveries", methods=["POST"])
@require_auth(roles=[ADMIN])
def retry_delivery(notification_id):
    notification = NotificationService.get(notification_id)
    delivery = EmailDeliveryService.retry(notification, g.user)
    return success(delivery.to_dict(), f"Notification {notification_id} delivered by e-mail", 201)


# Developed by: Zoulfikar Shokor
@deliveries_bp.route("/notifications/deliveries", methods=["GET"])
@require_auth(roles=[ADMIN, AUDITOR])
def list_deliveries():
    attempts = EmailDeliveryService.search(request.args.to_dict())
    return success({"count": len(attempts), "deliveries": [a.to_dict() for a in attempts]},
                   f"{len(attempts)} delivery attempt(s)")
