"""
Complaint model for electricity outage reports (Firestore-backed).
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Any, Dict, Optional

from app.models.user import _parse_dt


class ComplaintStatus(str, PyEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REJECTED = "rejected"


class ComplaintPriority(str, PyEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Complaint:
    id: str
    complaint_number: str
    title: str
    description: str
    locality: str
    reporter_id: str
    landmark: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    status: ComplaintStatus = ComplaintStatus.PENDING
    priority: ComplaintPriority = ComplaintPriority.MEDIUM
    assigned_operator_id: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    estimated_restoration: Optional[datetime] = None
    resolution_notes: Optional[str] = None

    @classmethod
    def from_dict(cls, doc_id: str, data: Dict[str, Any]) -> "Complaint":
        return cls(
            id=doc_id,
            complaint_number=data.get("complaint_number", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            locality=data.get("locality", ""),
            reporter_id=str(data.get("reporter_id", "")),
            landmark=data.get("landmark"),
            latitude=data.get("latitude"),
            longitude=data.get("longitude"),
            status=ComplaintStatus(data.get("status", ComplaintStatus.PENDING.value)),
            priority=ComplaintPriority(data.get("priority", ComplaintPriority.MEDIUM.value)),
            assigned_operator_id=data.get("assigned_operator_id"),
            created_at=_parse_dt(data.get("created_at")) or datetime.now(timezone.utc),
            updated_at=_parse_dt(data.get("updated_at")) or datetime.now(timezone.utc),
            resolved_at=_parse_dt(data.get("resolved_at")),
            estimated_restoration=_parse_dt(data.get("estimated_restoration")),
            resolution_notes=data.get("resolution_notes"),
        )

    def to_firestore(self) -> Dict[str, Any]:
        return {
            "complaint_number": self.complaint_number,
            "title": self.title,
            "description": self.description,
            "locality": self.locality,
            "landmark": self.landmark,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status.value,
            "priority": self.priority.value,
            "reporter_id": self.reporter_id,
            "assigned_operator_id": self.assigned_operator_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "resolved_at": self.resolved_at,
            "estimated_restoration": self.estimated_restoration,
            "resolution_notes": self.resolution_notes,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "complaint_number": self.complaint_number,
            "title": self.title,
            "description": self.description,
            "locality": self.locality,
            "landmark": self.landmark,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status.value,
            "priority": self.priority.value,
            "reporter_id": self.reporter_id,
            "assigned_operator_id": self.assigned_operator_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "estimated_restoration": (
                self.estimated_restoration.isoformat()
                if self.estimated_restoration
                else None
            ),
            "resolution_notes": self.resolution_notes,
        }
