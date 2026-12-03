"""Operator endpoints for the Reports circuit breakers (Sprint II enhancement). Developed by: Zoulfikar Shokor."""
from flask import Blueprint, g, request

from common.auth import require_auth
from common.clients import log_event
from common.errors import ValidationError, success
from common.roles import ADMIN, AUDITOR
from common.validators import reject_unknown_fields
from services.reports.circuit_breaker import BREAKERS

SOURCES = ("users", "assets", "incidents", "threats", "logs", "vulnerabilities")

reports_breakers_bp = Blueprint("reports_breakers", __name__)


# Developed by: Zoulfikar Shokor
@reports_breakers_bp.route("/reports/circuit-breakers", methods=["GET"])
@require_auth(roles=[ADMIN, AUDITOR])
def circuit_breakers():
    """State, failure count, counters and recent transitions of each source service's breaker."""
    return success(BREAKERS.snapshot(), "Circuit breaker status")


# Developed by: Zoulfikar Shokor
@reports_breakers_bp.route("/reports/circuit-breakers/reset", methods=["POST"])
@require_auth(roles=[ADMIN])
def reset_circuit_breakers():
    """Close the breakers (e.g. after a planned outage). Optional JSON body {"service": "<name>"} resets one;
    without a body every breaker is reset. The next call to each source is a real call."""
    service = None
    if request.get_data():                                  # a body was sent: it must be valid
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            raise ValidationError("Request body must be a valid JSON object")
        reject_unknown_fields(body, ("service",))
        service = body.get("service")
        if service not in SOURCES:
            raise ValidationError(f"Unknown source service '{service}'. Allowed values: {', '.join(SOURCES)}")
    count = BREAKERS.reset(service)
    target = f"the {service} circuit breaker" if service else f"{count} circuit breaker(s)"
    log_event(g.user["user_id"], "CIRCUIT_BREAKERS_RESET", f"{target} closed manually",
              severity="Warning", service="reports")
    return success({"reset": count, "service": service}, f"Reset {target} to closed")
