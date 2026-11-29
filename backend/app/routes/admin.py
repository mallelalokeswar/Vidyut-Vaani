"""
Admin routes — user management, complaint oversight, scheme management, stats (Firestore-backed).
"""
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from google.cloud.firestore_v1 import FieldFilter

from app.firebase_client import get_auth, get_db, paginate_items
from app.models.audit_log import AuditLog
from app.models.scheme import Scheme
from app.models.user import AccountStatus, User, UserRole
from app.services.auth_service import AuthService
from app.services.complaint_service import ComplaintService
from app.utils.decorators import admin_required, get_current_user_id
from app.utils.validators import (
    paginated_response,
    validate_email,
    validate_password_strength,
    validate_username,
)

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/dashboard", methods=["GET"])
@admin_required
def dashboard():
    complaint_stats = ComplaintService.get_stats()
    total_users = sum(1 for _ in get_db().collection("users").stream())
    return (
        jsonify(
            {
                "total_users": total_users,
                "complaints": complaint_stats,
            }
        ),
        200,
    )


@admin_bp.route("/users", methods=["GET"])
@admin_required
def list_users():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    role_filter = request.args.get("role")
    ref = get_db().collection("users")
    if role_filter:
        ref = ref.where(filter=FieldFilter("role", "==", role_filter))
    users = [User.from_dict(d.id, d.to_dict()) for d in ref.stream()]
    users.sort(key=lambda u: u.created_at, reverse=True)
    pagination = paginate_items(users, page, per_page)
    return jsonify(paginated_response(pagination, "users")), 200


@admin_bp.route("/users", methods=["POST"])
@admin_required
def create_user():
    """Admin endpoint to create a new Field Operator, Admin, or Citizen account."""
    admin_id = get_current_user_id()
    data = request.get_json(silent=True) or {}

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    role_str = (data.get("role") or "operator").strip().lower()

    errors = []
    if not full_name:
        errors.append("Full name is required.")
    if not validate_email(email):
        errors.append("A valid email address is required.")
    if not validate_username(username):
        errors.append("Username must be 3-30 alphanumeric characters or underscores.")
    errors.extend(validate_password_strength(password))
    try:
        role_enum = UserRole(role_str)
    except ValueError:
        errors.append(f"Invalid role '{role_str}'.")

    if errors:
        return jsonify({"error": " ".join(errors), "errors": errors}), 422

    if AuthService._find_user_by_field("email", email):
        return jsonify({"error": "An account with this email already exists."}), 409
    if AuthService._find_user_by_field("username", username):
        return jsonify({"error": "This username is already taken."}), 409

    fb_auth = get_auth()
    fb_user = fb_auth.create_user(
        email=email, password=password, display_name=full_name
    )
    fb_auth.set_custom_user_claims(fb_user.uid, {"role": role_enum.value})

    now = datetime.now(timezone.utc)
    user = User(
        id=fb_user.uid,
        full_name=full_name,
        email=email,
        username=username,
        role=role_enum,
        status=AccountStatus.ACTIVE,
        phone=data.get("phone"),
        locality=data.get("locality"),
        is_email_verified=bool(fb_user.email_verified),
        created_at=now,
        updated_at=now,
    )
    get_db().collection("users").document(user.id).set(user.to_firestore())
    AuthService._log(
        admin_id,
        "USER_CREATED",
        "user",
        user.id,
        {"username": user.username, "role": user.role.value},
    )

    return jsonify({"message": "User created.", "user": user.to_dict()}), 201


@admin_bp.route("/users/<string:user_id>", methods=["GET"])
@admin_required
def get_user(user_id):
    user = AuthService.get_user_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    return jsonify({"user": user.to_dict()}), 200


@admin_bp.route("/users/<string:user_id>/status", methods=["PATCH"])
@admin_required
def update_user_status(user_id):
    admin_id = get_current_user_id()
    data = request.get_json(silent=True) or {}
    new_status = data.get("status")
    try:
        status_enum = AccountStatus(new_status)
    except (ValueError, KeyError):
        return jsonify({"error": f"Invalid status '{new_status}'."}), 400

    user = AuthService.get_user_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404

    old_status = user.status.value
    user.status = status_enum
    now = datetime.now(timezone.utc)
    user.updated_at = now
    get_db().collection("users").document(user_id).update(
        {"status": status_enum.value, "updated_at": now}
    )
    AuthService._log(
        admin_id,
        "USER_STATUS_UPDATE",
        "user",
        user_id,
        {"from": old_status, "to": new_status},
    )
    return jsonify({"message": "User status updated.", "user": user.to_dict()}), 200


@admin_bp.route("/complaints", methods=["GET"])
@admin_required
def list_complaints():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status = request.args.get("status")
    pagination = ComplaintService.get_all_complaints(
        page=page, per_page=per_page, status=status
    )
    return jsonify(paginated_response(pagination, "complaints")), 200


@admin_bp.route("/complaints/<string:complaint_id>/assign", methods=["PATCH"])
@admin_required
def assign_complaint(complaint_id):
    admin_id = get_current_user_id()
    data = request.get_json(silent=True) or {}
    operator_id = data.get("operator_id")
    if not operator_id:
        return jsonify({"error": "operator_id is required."}), 400
    complaint = ComplaintService.assign_operator(complaint_id, str(operator_id), admin_id)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    return jsonify({"message": "Complaint assigned.", "complaint": complaint.to_dict()}), 200


@admin_bp.route("/schemes", methods=["GET"])
@admin_required
def list_schemes():
    docs = get_db().collection("schemes").stream()
    schemes = [Scheme.from_dict(d.id, d.to_dict()) for d in docs]
    schemes.sort(key=lambda s: s.created_at, reverse=True)
    return jsonify({"schemes": [s.to_dict() for s in schemes]}), 200


@admin_bp.route("/schemes", methods=["POST"])
@admin_required
def create_scheme():
    admin_id = get_current_user_id()
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("description"):
        return jsonify({"error": "name and description are required."}), 422
    now = datetime.now(timezone.utc)
    doc_ref = get_db().collection("schemes").document()
    scheme = Scheme(
        id=doc_ref.id,
        name=data["name"],
        description=data["description"],
        eligibility_criteria=data.get("eligibility_criteria"),
        benefits=data.get("benefits"),
        application_process=data.get("application_process"),
        created_by_id=admin_id,
        created_at=now,
        updated_at=now,
    )
    doc_ref.set(scheme.to_firestore())
    return jsonify({"message": "Scheme created.", "scheme": scheme.to_dict()}), 201


@admin_bp.route("/audit-logs", methods=["GET"])
@admin_required
def audit_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    docs = get_db().collection("audit_logs").stream()
    logs = [AuditLog.from_dict(d.id, d.to_dict()) for d in docs]
    logs.sort(key=lambda l: l.created_at, reverse=True)
    pagination = paginate_items(logs, page, per_page)
    return jsonify(paginated_response(pagination, "logs")), 200
