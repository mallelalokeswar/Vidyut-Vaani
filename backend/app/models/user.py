"""
User model with role-based access control (Firestore-backed).
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Any, Dict, Optional


class UserRole(str, PyEnum):
    """Supported roles."""

    CITIZEN = "citizen"
    ADMIN = "admin"
    OPERATOR = "operator"


class AccountStatus(str, PyEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"


def _parse_dt(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    return None


@dataclass
class User:
    id: str
    full_name: str
    email: str
    username: str
    role: UserRole = UserRole.CITIZEN
    status: AccountStatus = AccountStatus.ACTIVE
    phone: Optional[str] = None
    locality: Optional[str] = None
    meter_number: Optional[str] = None
    profile_picture_url: Optional[str] = None
    is_email_verified: bool = False
    last_login_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_dict(cls, doc_id: str, data: Dict[str, Any]) -> "User":
        return cls(
            id=doc_id,
            full_name=data.get("full_name", ""),
            email=data.get("email", ""),
            username=data.get("username", ""),
            role=UserRole(data.get("role", UserRole.CITIZEN.value)),
            status=AccountStatus(data.get("status", AccountStatus.ACTIVE.value)),
            phone=data.get("phone"),
            locality=data.get("locality"),
            meter_number=data.get("meter_number"),
            profile_picture_url=data.get("profile_picture_url"),
            is_email_verified=bool(data.get("is_email_verified", False)),
            last_login_at=_parse_dt(data.get("last_login_at")),
            created_at=_parse_dt(data.get("created_at")) or datetime.now(timezone.utc),
            updated_at=_parse_dt(data.get("updated_at")) or datetime.now(timezone.utc),
        )

    def to_firestore(self) -> Dict[str, Any]:
        return {
            "full_name": self.full_name,
            "email": self.email,
            "username": self.username,
            "role": self.role.value,
            "status": self.status.value,
            "phone": self.phone,
            "locality": self.locality,
            "meter_number": self.meter_number,
            "profile_picture_url": self.profile_picture_url,
            "is_email_verified": self.is_email_verified,
            "last_login_at": self.last_login_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "username": self.username,
            "role": self.role.value,
            "status": self.status.value,
            "phone": self.phone,
            "locality": self.locality,
            "meter_number": self.meter_number,
            "profile_picture_url": self.profile_picture_url,
            "is_email_verified": self.is_email_verified,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat(),
        }
