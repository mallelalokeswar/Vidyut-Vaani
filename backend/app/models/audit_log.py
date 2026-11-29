"""
Audit log model (Firestore-backed).
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.models.user import _parse_dt


@dataclass
class AuditLog:
    id: str
    action: str
    resource_type: str
    user_id: Optional[str] = None
    resource_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_dict(cls, doc_id: str, data: Dict[str, Any]) -> "AuditLog":
        return cls(
            id=doc_id,
            user_id=data.get("user_id"),
            action=data.get("action", ""),
            resource_type=data.get("resource_type", ""),
            resource_id=data.get("resource_id"),
            details=data.get("details") or {},
            created_at=_parse_dt(data.get("created_at")) or datetime.now(timezone.utc),
        )

    def to_firestore(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "details": self.details,
            "created_at": self.created_at,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "details": self.details,
            "created_at": self.created_at.isoformat(),
        }
