"""Security Response Recommendation endpoint (Sprint II enhancement). Developed by: Zoulfikar Shokor."""
from flask import Blueprint, request

from common.auth import require_auth
from common.errors import success
from common.roles import ADMIN, ANALYST, AUDITOR
from services.playbooks.recommendations import RecommendationService

recommendations_bp = Blueprint("playbook_recommendations", __name__)


# Developed by: Zoulfikar Shokor
@recommendations_bp.route("/playbooks/recommendations", methods=["GET"])
@require_auth(roles=[ADMIN, ANALYST, AUDITOR])
def recommend_playbooks():
    """Same roles as reading playbooks. For incident_id, the caller's token is forwarded to the Incidents
    service, so an analyst only gets recommendations for incidents they are allowed to see."""
    result = RecommendationService.recommend(request.args.to_dict(), request.headers.get("Authorization", ""))
    priority = result["priority"]
    return success(result, f"{result['count']} playbook(s) recommended; remediation priority {priority['level']} "
                           f"({priority['label']})")
