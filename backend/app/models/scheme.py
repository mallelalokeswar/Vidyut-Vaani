"""
Electricity subsidy scheme model (Firestore-backed).
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.models.user import _parse_dt


@dataclass
class Scheme:
    id: str
    name: str
    description: str
    created_by_id: str
    eligibility_criteria: Optional[str] = None
    benefits: Optional[str] = None
    application_process: Optional[str] = None
    is_active: bool = True
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_dict(cls, doc_id: str, data: Dict[str, Any]) -> "Scheme":
        return cls(
            id=doc_id,
            name=data.get("name", ""),
            description=data.get("description", ""),
            created_by_id=str(data.get("created_by_id", "")),
            eligibility_criteria=data.get("eligibility_criteria"),
            benefits=data.get("benefits"),
            application_process=data.get("application_process"),
            is_active=bool(data.get("is_active", True)),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
            created_at=_parse_dt(data.get("created_at")) or datetime.now(timezone.utc),
            updated_at=_parse_dt(data.get("updated_at")) or datetime.now(timezone.utc),
        )

    def to_firestore(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "eligibility_criteria": self.eligibility_criteria,
            "benefits": self.benefits,
            "application_process": self.application_process,
            "is_active": self.is_active,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "created_by_id": self.created_by_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "eligibility_criteria": self.eligibility_criteria,
            "benefits": self.benefits,
            "application_process": self.application_process,
            "is_active": self.is_active,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "created_at": self.created_at.isoformat(),
        }
