"""Operator endpoints for the Reports circuit breakers (Sprint II enhancement). Developed by: Zoulfikar Shokor."""
from flask import Blueprint, g

from common.auth import require_auth
from common.clients import log_event
from common.errors import success
from common.roles import ADMIN, AUDITOR
from services.reports.circuit_breaker import BREAKERS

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
    """Close every breaker (e.g. after a planned outage). The next call to each source is a real call."""
    count = BREAKERS.reset()
    log_event(g.user["user_id"], "CIRCUIT_BREAKERS_RESET", f"{count} circuit breaker(s) closed manually",
              severity="Warning", service="reports")
    return success({"reset": count}, f"{count} circuit breaker(s) reset to closed")
