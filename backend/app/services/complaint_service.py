"""
Complaint service — Firestore CRUD and status management.
"""
import random
import string
from datetime import datetime, timezone
from typing import Optional
from google.cloud.firestore_v1 import FieldFilter

from app.firebase_client import FirestorePagination, get_db, paginate_items
from app.models.audit_log import AuditLog
from app.models.complaint import Complaint, ComplaintPriority, ComplaintStatus


def _generate_complaint_number() -> str:
    chars = string.ascii_uppercase + string.digits
    suffix = "".join(random.choices(chars, k=6))
    return f"VV-{datetime.now(timezone.utc).strftime('%Y%m')}-{suffix}"


class ComplaintService:
    COL = "complaints"
    AUDIT_COL = "audit_logs"

    @classmethod
    def create_complaint(cls, reporter_id: str, data: dict) -> Complaint:
        now = datetime.now(timezone.utc)
        doc_ref = get_db().collection(cls.COL).document()
        complaint = Complaint(
            id=doc_ref.id,
            complaint_number=_generate_complaint_number(),
            title=data["title"],
            description=data["description"],
            locality=data["locality"],
            landmark=data.get("landmark"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            priority=ComplaintPriority(data.get("priority", "medium")),
            reporter_id=reporter_id,
            created_at=now,
            updated_at=now,
        )
        doc_ref.set(complaint.to_firestore())
        return complaint

    @classmethod
    def get_by_id(cls, complaint_id: str) -> Optional[Complaint]:
        doc = get_db().collection(cls.COL).document(complaint_id).get()
        if not doc.exists:
            return None
        return Complaint.from_dict(doc.id, doc.to_dict())

    @classmethod
    def get_citizen_complaints(
        cls, reporter_id: str, page: int = 1, per_page: int = 20
    ) -> FirestorePagination:
        docs = (
            get_db()
            .collection(cls.COL)
            .where(filter=FieldFilter("reporter_id", "==", reporter_id))
            .stream()
        )
        items = [Complaint.from_dict(d.id, d.to_dict()) for d in docs]
        items.sort(key=lambda c: c.created_at, reverse=True)
        return paginate_items(items, page, per_page)

    @classmethod
    def get_operator_complaints(
        cls, operator_id: str, page: int = 1, per_page: int = 20
    ) -> FirestorePagination:
        docs = (
            get_db()
            .collection(cls.COL)
            .where(filter=FieldFilter("assigned_operator_id", "==", operator_id))
            .stream()
        )
        items = [Complaint.from_dict(d.id, d.to_dict()) for d in docs]
        items.sort(key=lambda c: c.created_at, reverse=True)
        return paginate_items(items, page, per_page)

    @classmethod
    def get_all_complaints(
        cls, page: int = 1, per_page: int = 20, status: str = None
    ) -> FirestorePagination:
        ref = get_db().collection(cls.COL)
        if status:
            ref = ref.where(
                filter=FieldFilter("status", "==", ComplaintStatus(status).value)
            )
        items = [Complaint.from_dict(d.id, d.to_dict()) for d in ref.stream()]
        items.sort(key=lambda c: c.created_at, reverse=True)
        return paginate_items(items, page, per_page)

    @classmethod
    def update_complaint_status(
        cls,
        complaint_id: str,
        new_status: str,
        updated_by_id: str,
        resolution_notes: str = None,
        estimated_restoration: datetime = None,
    ) -> Optional[Complaint]:
        doc_ref = get_db().collection(cls.COL).document(complaint_id)
        doc = doc_ref.get()
        if not doc.exists:
            return None

        complaint = Complaint.from_dict(doc.id, doc.to_dict())
        old_status = complaint.status.value
        now = datetime.now(timezone.utc)

        updates = {
            "status": ComplaintStatus(new_status).value,
            "updated_at": now,
        }
        complaint.status = ComplaintStatus(new_status)
        complaint.updated_at = now
        if resolution_notes:
            updates["resolution_notes"] = resolution_notes
            complaint.resolution_notes = resolution_notes
        if estimated_restoration:
            updates["estimated_restoration"] = estimated_restoration
            complaint.estimated_restoration = estimated_restoration
        if new_status == "resolved":
            updates["resolved_at"] = now
            complaint.resolved_at = now

        doc_ref.update(updates)

        log = AuditLog(
            id="",
            user_id=updated_by_id,
            action="COMPLAINT_STATUS_UPDATE",
            resource_type="complaint",
            resource_id=complaint_id,
            details={"from": old_status, "to": new_status},
        )
        get_db().collection(cls.AUDIT_COL).add(log.to_firestore())
        return complaint

    @classmethod
    def assign_operator(
        cls, complaint_id: str, operator_id: str, assigned_by_id: str
    ) -> Optional[Complaint]:
        doc_ref = get_db().collection(cls.COL).document(complaint_id)
        doc = doc_ref.get()
        if not doc.exists:
            return None

        now = datetime.now(timezone.utc)
        doc_ref.update(
            {
                "assigned_operator_id": operator_id,
                "status": ComplaintStatus.ASSIGNED.value,
                "updated_at": now,
            }
        )
        complaint = Complaint.from_dict(doc.id, doc.to_dict())
        complaint.assigned_operator_id = operator_id
        complaint.status = ComplaintStatus.ASSIGNED
        complaint.updated_at = now
        return complaint

    @classmethod
    def get_stats(cls) -> dict:
        docs = get_db().collection(cls.COL).stream()
        total = pending = in_progress = resolved = active_outages = 0
        for d in docs:
            total += 1
            st = (d.to_dict() or {}).get("status")
            if st == ComplaintStatus.PENDING.value:
                pending += 1
                active_outages += 1
            elif st == ComplaintStatus.IN_PROGRESS.value:
                in_progress += 1
                active_outages += 1
            elif st == ComplaintStatus.RESOLVED.value:
                resolved += 1
        return {
            "total": total,
            "pending": pending,
            "in_progress": in_progress,
            "resolved": resolved,
            "active_outages": active_outages,
        }
