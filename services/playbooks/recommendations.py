"""Security Response Recommendation (Sprint II enhancement). Developed by: Zoulfikar Shokor.

GET /playbooks/recommendations?incident_id=<id>[&limit=3]
GET /playbooks/recommendations?category=<category>&severity=<severity>[&asset_criticality=<level>][&limit=3]

Suggests which response playbooks to run for an incident and how urgently. The rules are deterministic
and explainable: every result carries the reasons that produced it.

Data used
  - the incident (category, severity, status, asset), read from the Incidents service with the CALLER's own
    token, so the Incidents service's access rules decide who may see which incident;
  - the asset's criticality, read from the Assets service (GET /internal/assets/<id>, service key);
  - the playbook catalogue and the number of response steps each playbook defines (this service).

Remediation priority  score = severity weight (Low 1, Medium 2, High 3, Critical 4)
                             + asset criticality bonus (Critical +2, High +1, Medium/Low/unknown 0)
    score >= 5 -> P1 respond within 1 h | 4 -> P2 4 h | 3 -> P3 24 h | <= 2 -> P4 72 h
    A Resolved or Closed incident is P4 with no response deadline: nothing is left to contain.

Playbook match score  (only playbooks for the incident's category, or generic "Other" playbooks)
    same category +10 | generic "Other" playbook +2
    same severity +5 | one level apart +3 | two levels apart +1
    at least one response step defined +1 (a playbook without steps is listed but flagged)
    ranked by score, then number of steps, then id; `limit` results (default 3, 1..10).
"""
import requests
from sqlalchemy import func

from common.clients import fetch_service
from common.config import Config, service_url
from common.db import db
from common.enums import INCIDENT_CATEGORIES, SEVERITIES
from common.errors import APIError, AuthError, ForbiddenError, NotFoundError, ValidationError
from common.validators import reject_unknown_fields, validate_enum
from models.playbooks import Playbook, ResponseAction

SEVERITY_WEIGHT = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
CRITICALITY_BONUS = {"Critical": 2, "High": 1, "Medium": 0, "Low": 0}
PRIORITIES = (  # (minimum score, level, label, respond within hours)
    (5, "P1", "Critical", 1), (4, "P2", "High", 4), (3, "P3", "Medium", 24), (0, "P4", "Low", 72))
FINISHED_STATUSES = ("Resolved", "Closed")
PARAMS = ("incident_id", "category", "severity", "asset_criticality", "limit")


# Developed by: Zoulfikar Shokor
def fetch_incident(incident_id, authorization):
    """GET the incident from the Incidents service as the caller. Returns (status_code, data); None = down."""
    try:
        response = requests.get(f"{service_url('incidents')}/incidents/{incident_id}",
                                headers={"Authorization": authorization}, timeout=Config.HTTP_TIMEOUT)
        return response.status_code, response.json().get("data")
    except (requests.RequestException, ValueError):
        return None, None


class RecommendationService:

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def _parse(params):
        reject_unknown_fields(params, PARAMS)
        limit = params.get("limit", "3").strip()
        if not limit.isdigit() or not 1 <= int(limit) <= 10:
            raise ValidationError("'limit' must be a whole number from 1 to 10")
        by_incident = "incident_id" in params
        by_criteria = any(k in params for k in ("category", "severity", "asset_criticality"))
        if by_incident == by_criteria:
            raise ValidationError("Give either 'incident_id', or 'category' and 'severity' (optionally "
                                  "'asset_criticality'), but not both")
        if by_incident:
            raw = params["incident_id"].strip()
            if not raw.isdigit() or not 0 < int(raw) < 2**63:
                raise ValidationError("'incident_id' must be a positive integer")
            return {"incident_id": int(raw), "limit": int(limit)}
        missing = [k for k in ("category", "severity") if not params.get(k, "").strip()]
        if missing:
            raise ValidationError(f"Missing required parameter(s): {', '.join(missing)}")
        criteria = {"category": validate_enum(params["category"], INCIDENT_CATEGORIES, "category"),
                    "severity": validate_enum(params["severity"], SEVERITIES, "severity"),
                    "asset_criticality": None, "status": None, "limit": int(limit)}
        if params.get("asset_criticality"):
            criteria["asset_criticality"] = validate_enum(params["asset_criticality"], SEVERITIES,
                                                          "asset_criticality")
        return criteria

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def _load_incident(incident_id, authorization):
        status, data = fetch_incident(incident_id, authorization)
        if status == 200 and data:
            return data
        if status == 404:
            raise NotFoundError(f"Incident {incident_id} not found")
        if status == 403:
            raise ForbiddenError(f"You are not allowed to view incident {incident_id}")
        if status == 401:
            raise AuthError("The Incidents service rejected the authentication token")
        raise APIError(f"Cannot load incident {incident_id}: Incidents Service unavailable", 503)

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def _asset_criticality(asset_id, notes):
        """Criticality of the incident's asset. Degrades instead of failing: the priority is still useful."""
        if asset_id is None:
            notes.append("Incident has no affected asset: no criticality bonus")
            return None
        status, asset = fetch_service("assets", f"/internal/assets/{asset_id}")
        if status == 200 and asset:
            return asset["criticality"]
        notes.append(f"Asset {asset_id} criticality unavailable "
                     f"({'asset not found' if status == 404 else 'Assets Service unavailable'}): no bonus applied")
        return None

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def priority(severity, asset_criticality, status=None):
        weight, bonus = SEVERITY_WEIGHT[severity], CRITICALITY_BONUS.get(asset_criticality, 0)
        score = weight + bonus
        reasons = [f"{severity} severity: +{weight}"]
        reasons.append(f"{asset_criticality} asset criticality: +{bonus}" if asset_criticality
                       else "asset criticality unknown: +0")
        if status in FINISHED_STATUSES:
            return {"level": "P4", "label": "Low", "score": score, "respond_within_hours": None,
                    "reasons": reasons + [f"incident is already {status}: no active response required"]}
        _, level, label, hours = next(p for p in PRIORITIES if score >= p[0])
        return {"level": level, "label": label, "score": score, "respond_within_hours": hours, "reasons": reasons}

    # Developed by: Zoulfikar Shokor
    @staticmethod
    def rank_playbooks(category, severity, limit):
        """One query: candidate playbooks with their number of response steps; scored and ranked in Python."""
        steps = (db.session.query(ResponseAction.playbook_id, func.count(ResponseAction.id).label("steps"))
                 .group_by(ResponseAction.playbook_id).subquery())
        rows = (db.session.query(Playbook, func.coalesce(steps.c.steps, 0))
                .outerjoin(steps, steps.c.playbook_id == Playbook.id)
                .filter(Playbook.incident_category.in_({category, "Other"})).all())
        ranked = []
        for playbook, step_count in rows:
            reasons, score = [], 0
            if playbook.incident_category == category:
                score += 10
                reasons.append(f"written for {category} incidents (+10)")
            else:
                score += 2
                reasons.append("generic playbook for any category (+2)")
            gap = abs(SEVERITIES.index(playbook.severity) - SEVERITIES.index(severity))
            points = {0: 5, 1: 3, 2: 1}.get(gap, 0)
            score += points
            reasons.append(f"rated {playbook.severity}, {'same severity' if gap == 0 else f'{gap} level(s) from {severity}'}"
                           f" (+{points})")
            if step_count:
                score += 1
                reasons.append(f"{step_count} response step(s) defined (+1)")
            else:
                reasons.append("no response steps defined yet: add actions before using it")
            ranked.append({"playbook_id": playbook.id, "name": playbook.name,
                           "incident_category": playbook.incident_category, "severity": playbook.severity,
                           "steps": step_count, "match_score": score, "reasons": reasons})
        ranked.sort(key=lambda r: (-r["match_score"], -r["steps"], r["playbook_id"]))
        return ranked[:limit]

    # Developed by: Zoulfikar Shokor
    @classmethod
    def recommend(cls, params, authorization):
        query = cls._parse(params)
        notes = []
        if "incident_id" in query:
            incident = cls._load_incident(query["incident_id"], authorization)
            subject = {"incident": {k: incident.get(k) for k in ("id", "title", "category", "severity", "status",
                                                                 "asset_id")}}
            category, severity, status = incident["category"], incident["severity"], incident["status"]
            criticality = cls._asset_criticality(incident.get("asset_id"), notes)
        else:
            subject = {"criteria": {k: query[k] for k in ("category", "severity", "asset_criticality")}}
            category, severity, status = query["category"], query["severity"], None
            criticality = query["asset_criticality"]
        recommendations = cls.rank_playbooks(category, severity, query["limit"])
        if not recommendations:
            notes.append(f"No playbook covers {category} incidents yet: create one (POST /playbooks)")
        return {**subject, "asset_criticality": criticality, "priority": cls.priority(severity, criticality, status),
                "count": len(recommendations), "recommendations": recommendations, "notes": notes}
