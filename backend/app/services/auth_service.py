"""
Authentication service — Firebase Auth + Firestore user management & token handling.
"""
from datetime import datetime, timezone
from typing import Optional, Tuple
import requests
from flask import current_app
from flask_jwt_extended import create_access_token, create_refresh_token
from google.cloud.firestore_v1 import FieldFilter

from app.firebase_client import get_auth, get_db
from app.models.audit_log import AuditLog
from app.models.user import AccountStatus, User, UserRole


class AuthService:
    USERS_COL = "users"
    BLOCKLIST_COL = "token_blocklist"
    AUDIT_COL = "audit_logs"

    @classmethod
    def _find_user_by_field(cls, field_name: str, value: str) -> Optional[User]:
        db = get_db()
        docs = (
            db.collection(cls.USERS_COL)
            .where(filter=FieldFilter(field_name, "==", value))
            .limit(1)
            .stream()
        )
        for doc in docs:
            return User.from_dict(doc.id, doc.to_dict())
        return None

    @classmethod
    def get_user_by_id(cls, uid: str) -> Optional[User]:
        db = get_db()
        doc = db.collection(cls.USERS_COL).document(uid).get()
        if not doc.exists:
            return None
        return User.from_dict(doc.id, doc.to_dict())

    @classmethod
    def register_citizen(cls, data: dict) -> User:
        """Register a new citizen account in Firebase Auth and Firestore."""
        email = data["email"].lower()
        username = data["username"].lower()

        if cls._find_user_by_field("email", email):
            raise ValueError("An account with this email already exists.")
        if cls._find_user_by_field("username", username):
            raise ValueError("This username is already taken.")

        fb_auth = get_auth()
        fb_user = fb_auth.create_user(
            email=email,
            password=data["password"],
            display_name=data["full_name"],
        )
        fb_auth.set_custom_user_claims(fb_user.uid, {"role": UserRole.CITIZEN.value})

        now = datetime.now(timezone.utc)
        user = User(
            id=fb_user.uid,
            full_name=data["full_name"],
            email=email,
            username=username,
            role=UserRole.CITIZEN,
            status=AccountStatus.ACTIVE,
            phone=data.get("phone"),
            locality=data.get("locality"),
            meter_number=data.get("meter_number"),
            is_email_verified=bool(fb_user.email_verified),
            created_at=now,
            updated_at=now,
        )
        get_db().collection(cls.USERS_COL).document(user.id).set(user.to_firestore())
        cls._log(user.id, "REGISTER", "user", user.id, {"email": user.email})
        return user

    @classmethod
    def _verify_firebase_password(cls, email: str, password: str) -> bool:
        """Verify email/password against Firebase Auth Identity Toolkit REST API."""
        api_key = current_app.config.get("FIREBASE_WEB_API_KEY", "")
        if not api_key:
            raise ValueError(
                "FIREBASE_WEB_API_KEY is not configured; use Firebase Client SDK login."
            )
        url = (
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"
            f"?key={api_key}"
        )
        resp = requests.post(
            url,
            json={"email": email, "password": password, "returnSecureToken": True},
            timeout=10,
        )
        return resp.status_code == 200

    @classmethod
    def login(
        cls, identifier: str, password: str, requested_role: str, ip: str = None
    ) -> Tuple[User, str, str]:
        """
        Authenticate user via Firebase Auth + Firestore profile.
        Verifies backend role == requested_role.
        """
        ident = identifier.lower()
        user = cls._find_user_by_field("email", ident) or cls._find_user_by_field(
            "username", ident
        )
        if not user:
            raise ValueError("Invalid credentials.")

        if not cls._verify_firebase_password(user.email, password):
            cls._log(None, "LOGIN_FAILED", "user", None, {"identifier": identifier})
            raise ValueError("Invalid credentials.")

        if user.status == AccountStatus.SUSPENDED:
            raise PermissionError("Your account has been suspended. Contact support.")
        if user.status == AccountStatus.INACTIVE:
            raise PermissionError("Your account is inactive.")

        if user.role.value != requested_role:
            cls._log(
                user.id,
                "ROLE_MISMATCH",
                "user",
                user.id,
                {"requested": requested_role, "actual": user.role.value},
            )
            raise PermissionError(
                f"Your account is registered as '{user.role.value}', "
                f"not '{requested_role}'. Please select the correct role."
            )

        now = datetime.now(timezone.utc)
        user.last_login_at = now
        user.updated_at = now
        get_db().collection(cls.USERS_COL).document(user.id).update(
            {"last_login_at": now, "updated_at": now}
        )

        additional_claims = {
            "role": user.role.value,
            "username": user.username,
            "full_name": user.full_name,
        }
        access_token = create_access_token(
            identity=user.id, additional_claims=additional_claims
        )
        refresh_token = create_refresh_token(
            identity=user.id, additional_claims=additional_claims
        )

        cls._log(user.id, "LOGIN_SUCCESS", "user", user.id, {"ip": ip})
        return user, access_token, refresh_token

    @classmethod
    def verify_role_session(cls, uid: str, requested_role: str, ip: str = None) -> User:
        """
        Verify a Firebase-authenticated user's profile, status, and role in Firestore.
        Used when the client signs in with Firebase Auth directly.
        """
        user = cls.get_user_by_id(uid)
        if not user:
            raise ValueError("User profile not found in Firestore.")
        if user.status == AccountStatus.SUSPENDED:
            raise PermissionError("Your account has been suspended. Contact support.")
        if user.status == AccountStatus.INACTIVE:
            raise PermissionError("Your account is inactive.")
        if requested_role and user.role.value != requested_role:
            cls._log(
                user.id,
                "ROLE_MISMATCH",
                "user",
                user.id,
                {"requested": requested_role, "actual": user.role.value},
            )
            raise PermissionError(
                f"Your account is registered as '{user.role.value}', "
                f"not '{requested_role}'. Please select the correct role."
            )

        now = datetime.now(timezone.utc)
        user.last_login_at = now
        get_db().collection(cls.USERS_COL).document(user.id).update(
            {"last_login_at": now, "updated_at": now}
        )
        cls._log(user.id, "LOGIN_SUCCESS", "user", user.id, {"ip": ip})
        return user

    @classmethod
    def refresh_token(cls, user_id: str, additional_claims: dict) -> str:
        """Issue a new access token from a valid refresh token."""
        user = cls.get_user_by_id(user_id)
        if not user or user.status != AccountStatus.ACTIVE:
            raise PermissionError("Account not accessible.")
        claims = {
            "role": user.role.value,
            "username": user.username,
            "full_name": user.full_name,
        }
        return create_access_token(identity=user.id, additional_claims=claims)

    @classmethod
    def logout(cls, jti: str, token_type: str, user_id: str) -> None:
        """Revoke a token by adding it to the Firestore blocklist."""
        get_db().collection(cls.BLOCKLIST_COL).document(jti).set(
            {
                "jti": jti,
                "token_type": token_type,
                "user_id": user_id,
                "created_at": datetime.now(timezone.utc),
            }
        )
        cls._log(user_id, "LOGOUT", "user", user_id, {})

    @classmethod
    def is_token_revoked(cls, jwt_header, jwt_payload) -> bool:
        jti = jwt_payload["jti"]
        doc = get_db().collection(cls.BLOCKLIST_COL).document(jti).get()
        return doc.exists

    @classmethod
    def _log(cls, user_id, action, resource_type, resource_id, details) -> None:
        log = AuditLog(
            id="",
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
        )
        get_db().collection(cls.AUDIT_COL).add(log.to_firestore())
