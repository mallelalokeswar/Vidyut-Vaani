"""
Route decorators for role-based access control (supports Firebase ID tokens and Flask JWTs).
"""
from functools import wraps
from flask import g, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

from app.firebase_client import get_auth
from app.models.user import AccountStatus, UserRole
from app.services.auth_service import AuthService


def get_current_user_id() -> str:
    """Return the authenticated user's UID from request context."""
    if hasattr(g, "current_user_id") and g.current_user_id:
        return g.current_user_id
    return str(get_jwt_identity())


def _authenticate_request():
    """
    Attempt Firebase ID token verification first; fall back to Flask-JWT-Extended.
    Sets g.current_user_id and g.current_user_role.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            decoded = get_auth().verify_id_token(token)
            uid = decoded["uid"]
            role = decoded.get("role")
            user = AuthService.get_user_by_id(uid)
            if user:
                if user.status != AccountStatus.ACTIVE:
                    return jsonify({"error": "Forbidden", "message": "Account is not active."}), 403
                role = user.role.value
            if not role:
                return jsonify({"error": "Forbidden", "message": "User role not assigned."}), 403
            g.current_user_id = uid
            g.current_user_role = role
            return None
        except Exception:
            # Fall through to Flask-JWT-Extended verification
            pass

    verify_jwt_in_request()
    claims = get_jwt()
    g.current_user_id = str(get_jwt_identity())
    g.current_user_role = claims.get("role")
    return None


def roles_required(*roles: UserRole):
    """
    Decorator that enforces token presence and verifies the user's role claim
    is in the allowed set. Backend is authoritative.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            err_resp = _authenticate_request()
            if err_resp is not None:
                return err_resp
            user_role = g.current_user_role
            allowed = {r.value if isinstance(r, UserRole) else r for r in roles}
            if user_role not in allowed:
                return jsonify(
                    {
                        "error": "Forbidden",
                        "message": "You do not have permission to access this resource.",
                    }
                ), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def citizen_required(fn):
    return roles_required(UserRole.CITIZEN)(fn)


def admin_required(fn):
    return roles_required(UserRole.ADMIN)(fn)


def operator_required(fn):
    return roles_required(UserRole.OPERATOR)(fn)


def admin_or_operator_required(fn):
    return roles_required(UserRole.ADMIN, UserRole.OPERATOR)(fn)
