"""
Citizen-facing routes (Firestore-backed).
"""
from flask import Blueprint, jsonify, request

from app.firebase_client import get_db
from app.models.scheme import Scheme
from app.services.complaint_service import ComplaintService
from app.utils.decorators import citizen_required, get_current_user_id
from app.utils.validators import paginated_response

citizen_bp = Blueprint("citizen", __name__)


@citizen_bp.route("/dashboard", methods=["GET"])
@citizen_required
def dashboard():
    """Return summary data for the citizen dashboard."""
    user_id = get_current_user_id()
    pagination = ComplaintService.get_citizen_complaints(user_id, page=1, per_page=5)
    stats = {
        "my_complaints": pagination.total,
        "pending": sum(1 for c in pagination.items if c.status.value == "pending"),
        "resolved": sum(1 for c in pagination.items if c.status.value == "resolved"),
    }
    return (
        jsonify(
            {
                "summary": stats,
                "recent_complaints": [c.to_dict() for c in pagination.items],
            }
        ),
        200,
    )


@citizen_bp.route("/complaints", methods=["GET"])
@citizen_required
def list_complaints():
    user_id = get_current_user_id()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    pagination = ComplaintService.get_citizen_complaints(
        user_id, page=page, per_page=per_page
    )
    return jsonify(paginated_response(pagination, "complaints")), 200


@citizen_bp.route("/complaints", methods=["POST"])
@citizen_required
def create_complaint():
    user_id = get_current_user_id()
    data = request.get_json(silent=True) or {}
    errors = []
    if not data.get("title", "").strip():
        errors.append("Complaint title is required.")
    if not data.get("description", "").strip():
        errors.append("Description is required.")
    if not data.get("locality", "").strip():
        errors.append("Locality is required.")
    if errors:
        return jsonify({"errors": errors}), 422
    complaint = ComplaintService.create_complaint(user_id, data)
    return (
        jsonify({"message": "Complaint submitted.", "complaint": complaint.to_dict()}),
        201,
    )


@citizen_bp.route("/complaints/<string:complaint_id>", methods=["GET"])
@citizen_required
def get_complaint(complaint_id):
    user_id = get_current_user_id()
    complaint = ComplaintService.get_by_id(complaint_id)
    if not complaint:
        return jsonify({"error": "Complaint not found."}), 404
    if complaint.reporter_id != user_id:
        return jsonify({"error": "Forbidden"}), 403
    return jsonify({"complaint": complaint.to_dict()}), 200


@citizen_bp.route("/schemes", methods=["GET"])
@citizen_required
def list_schemes():
    """Return active electricity subsidy schemes for citizens."""
    docs = get_db().collection("schemes").where("is_active", "==", True).stream()
    schemes = [Scheme.from_dict(d.id, d.to_dict()) for d in docs]
    schemes.sort(key=lambda s: s.created_at, reverse=True)
    return jsonify({"schemes": [s.to_dict() for s in schemes]}), 200
