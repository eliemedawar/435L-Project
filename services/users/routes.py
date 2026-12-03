"""REST endpoints of the Users and Identity Management Service (port 5001)."""
from functools import wraps

from flask import Blueprint, g, request

from common.auth import optional_user, require_auth, require_service
from common.clients import log_event
from common.config import Config
from common.errors import ForbiddenError, success
from common.ratelimit import client_ip, rate_limit
from common.roles import ADMIN, ALL_ROLES, AUDITOR, USER
from common.validators import get_json_body
from services.users.service import MfaService, UserService

users_bp = Blueprint("users", __name__)


def _login_key():
    """Rate-limit key for logins: client address + account, so one attacker can't lock out everyone."""
    body = request.get_json(silent=True) or {}
    account = body.get("username") or body.get("email") or ""
    return f"{client_ip()}|{str(account).strip().lower()}"


def _require_admin_mfa(description):
    """Sprint II MFA enforcement: sensitive admin operations need a token from an MFA login."""
    if Config.MFA_ENFORCE_ADMIN and g.user["role"] == ADMIN and not g.user.get("mfa"):
        log_event(g.user["user_id"], "MFA_ENFORCEMENT_BLOCKED", f"'{g.user['username']}' tried to {description} "
                  "without an MFA sign-in", severity="Warning")
        raise ForbiddenError("This operation requires an administrator signed in with multi-factor "
                             "authentication. Set up MFA (POST /users/mfa/setup) and log in with your code")


def admin_mfa_required(description):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            _require_admin_mfa(description)
            return view(*args, **kwargs)
        return wrapper
    return decorator


# Developed by: Elie Medawar
@users_bp.route("/users/register", methods=["POST"])
@rate_limit("register", default="10/3600", key=client_ip)
def register_user():
    """Public self-registration (role 'user'), or an admin creating any account when a token is sent."""
    user = UserService.register(get_json_body(), actor=optional_user())
    return success(user.to_dict(), "User registered successfully", 201)


# Developed by: Elie Medawar
@users_bp.route("/users/login", methods=["POST"])
@rate_limit("login", default="5/60", key=_login_key)
def login():
    token, user = UserService.login(get_json_body())
    return success({"token": token, "token_type": "Bearer", "user": user.to_dict()}, "Login successful")


# Developed by: Elie Medawar
@users_bp.route("/users/<int:user_id>", methods=["PUT"])
@require_auth(roles=[ADMIN, USER])
def update_user(user_id):
    body = get_json_body()
    if {"role", "account_status"} & set(body) and g.user["role"] == ADMIN:
        _require_admin_mfa(f"change the role/status of user {user_id}")
    user = UserService.update(user_id, body, g.user)
    return success(user.to_dict(), "User updated successfully")


# Developed by: Elie Medawar
@users_bp.route("/users/<int:user_id>", methods=["DELETE"])
@require_auth(roles=[ADMIN])
@admin_mfa_required("delete a user")
def delete_user(user_id):
    UserService.delete(user_id, g.user)
    return success(None, f"User {user_id} deleted successfully")


# Developed by: Elie Medawar
@users_bp.route("/users", methods=["GET"])
@require_auth(roles=[ADMIN, AUDITOR])
def get_all_users():
    users = UserService.list_public(role=request.args.get("role"))
    return success({"count": len(users), "users": users}, "Users retrieved successfully")


# Developed by: Elie Medawar
@users_bp.route("/users/<string:username>", methods=["GET"])
@require_auth(roles=[ADMIN, AUDITOR, USER])
def get_user_by_username(username):
    user = UserService.get_by_username(username, g.user)
    return success(user.to_dict(), "User retrieved successfully")


# ---------- internal endpoints (other services only, X-Service-Key) ----------

# Developed by: Elie Medawar
@users_bp.route("/internal/users/<int:user_id>", methods=["GET"])
@require_service
def internal_get_user(user_id):
    return success(UserService.get_by_id(user_id).to_dict())


# Developed by: Elie Medawar
@users_bp.route("/internal/users", methods=["GET"])
@require_service
def internal_list_users():
    return success(UserService.list_public(role=request.args.get("role")))


# Developed by: Elie Medawar
@users_bp.route("/internal/stats", methods=["GET"])
@require_service
def internal_stats():
    return success(UserService.stats())


# ---------- Sprint II: multi-factor authentication (TOTP) ----------

# Developed by: Elie Medawar
@users_bp.route("/users/mfa/setup", methods=["POST"])
@require_auth(roles=list(ALL_ROLES))
def mfa_setup():
    return success(MfaService.setup(g.user), "MFA secret created. Confirm it with POST /users/mfa/verify")


# Developed by: Elie Medawar
@users_bp.route("/users/mfa/verify", methods=["POST"])
@require_auth(roles=list(ALL_ROLES))
@rate_limit("mfa", default="5/60", key=lambda: str(g.user["user_id"]))
def mfa_verify():
    user = MfaService.verify(get_json_body(), g.user)
    return success(user.to_dict(), "MFA enabled: future logins need a code from the authenticator app")


# Developed by: Elie Medawar
@users_bp.route("/users/mfa/disable", methods=["POST"])
@require_auth(roles=list(ALL_ROLES))
@rate_limit("mfa", default="5/60", key=lambda: str(g.user["user_id"]))
def mfa_disable():
    user = MfaService.disable(get_json_body(), g.user)
    return success(user.to_dict(), "MFA disabled")
