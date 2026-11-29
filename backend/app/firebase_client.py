"""
Firebase Admin SDK initialization and Firestore/Auth helpers.
"""
import json
import math
import os
from dataclasses import dataclass
from typing import Any, List, Optional

import firebase_admin
from firebase_admin import auth as fb_auth, credentials, firestore
from flask import current_app

_firestore_client: Optional[Any] = None


def init_firebase(app=None) -> None:
    """Initialize Firebase Admin SDK once per process."""
    if firebase_admin._apps:
        return

    cfg = app.config if app is not None else current_app.config
    if cfg.get("TESTING"):
        return

    project_id = cfg.get("FIREBASE_PROJECT_ID") or os.getenv(
        "FIREBASE_PROJECT_ID", "vidyut-vaani-app-2026"
    )
    cred_json = cfg.get("FIREBASE_CREDENTIALS_JSON") or os.getenv(
        "FIREBASE_CREDENTIALS_JSON", ""
    )
    cred_path = cfg.get("FIREBASE_CREDENTIALS_PATH") or os.getenv(
        "FIREBASE_CREDENTIALS_PATH", ""
    )

    cred = None
    if cred_json:
        try:
            cred = credentials.Certificate(json.loads(cred_json))
        except Exception as e:
            print(f"Warning: Failed to parse FIREBASE_CREDENTIALS_JSON: {e}")
    elif cred_path and os.path.exists(cred_path):
        cred = credentials.Certificate(cred_path)

    options = {"projectId": project_id}
    try:
        if cred is not None:
            firebase_admin.initialize_app(cred, options)
        else:
            firebase_admin.initialize_app(options=options)
    except ValueError:
        # App may already exist
        pass


def set_firestore_client(client: Any) -> None:
    """Override the Firestore client (used in unit tests)."""
    global _firestore_client
    _firestore_client = client


def get_db() -> Any:
    """Return the active Firestore client."""
    global _firestore_client
    if _firestore_client is not None:
        return _firestore_client
    init_firebase()
    try:
        _firestore_client = firestore.client()
        return _firestore_client
    except Exception as e:
        raise RuntimeError(
            "Firestore client could not be initialized on the server. "
            "Please add FIREBASE_CREDENTIALS_JSON to your Vercel Environment Variables. "
            f"Details: {e}"
        ) from e


def get_auth():
    """Return the Firebase Auth module after ensuring initialization."""
    init_firebase()
    return fb_auth


@dataclass
class FirestorePagination:
    """Lightweight pagination container matching paginated_response()."""

    items: List[Any]
    page: int
    per_page: int
    total: int

    @property
    def pages(self) -> int:
        if self.per_page <= 0:
            return 0
        return math.ceil(self.total / self.per_page)

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def has_prev(self) -> bool:
        return self.page > 1


def paginate_items(items: List[Any], page: int, per_page: int) -> FirestorePagination:
    """Slice a list of items into a FirestorePagination object."""
    page = max(1, page)
    per_page = max(1, per_page)
    total = len(items)
    start = (page - 1) * per_page
    end = start + per_page
    return FirestorePagination(
        items=items[start:end],
        page=page,
        per_page=per_page,
        total=total,
    )
