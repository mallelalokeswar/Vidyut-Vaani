"""
Pytest configuration and shared in-memory Firebase/Firestore fixtures.
"""
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app import create_app, firebase_client
from app.models.user import AccountStatus, User, UserRole
from app.services.auth_service import AuthService


class _FakeDocSnapshot:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data) if self._data is not None else None


class _FakeDocRef:
    def __init__(self, store, col_name, doc_id):
        self._store = store
        self._col_name = col_name
        self.id = doc_id

    def get(self):
        data = self._store.setdefault(self._col_name, {}).get(self.id)
        return _FakeDocSnapshot(self.id, data)

    def set(self, data):
        self._store.setdefault(self._col_name, {})[self.id] = dict(data)

    def update(self, data):
        col = self._store.setdefault(self._col_name, {})
        if self.id not in col:
            raise KeyError(f"Document {self.id} not found")
        col[self.id].update(data)


class _FakeQuery:
    def __init__(self, store, col_name, filters=None, limit_n=None):
        self._store = store
        self._col_name = col_name
        self._filters = filters or []
        self._limit_n = limit_n

    def where(self, field=None, op=None, value=None, *, filter=None):
        if filter is not None:
            field = filter.field_path
            op = filter.op_string
            value = filter.value
        return _FakeQuery(
            self._store, self._col_name, self._filters + [(field, op, value)], self._limit_n
        )

    def limit(self, n):
        return _FakeQuery(self._store, self._col_name, self._filters, n)

    def stream(self):
        col = self._store.setdefault(self._col_name, {})
        results = []
        for doc_id, data in col.items():
            match = True
            for field, op, val in self._filters:
                if op == "==" and data.get(field) != val:
                    match = False
                    break
            if match:
                results.append(_FakeDocSnapshot(doc_id, data))
        if self._limit_n is not None:
            results = results[: self._limit_n]
        return results


class _FakeCollection(_FakeQuery):
    def document(self, doc_id=None):
        return _FakeDocRef(self._store, self._col_name, doc_id or uuid.uuid4().hex)

    def add(self, data):
        doc_id = uuid.uuid4().hex
        self._store.setdefault(self._col_name, {})[doc_id] = dict(data)
        return None, _FakeDocRef(self._store, self._col_name, doc_id)


class FakeFirestoreClient:
    def __init__(self):
        self._store = {}

    def collection(self, name):
        return _FakeCollection(self._store, name)

    def clear(self):
        self._store.clear()


class FakeFirebaseAuth:
    def __init__(self):
        self.users = {}  # email -> {uid, password, role}

    def create_user(self, email, password, display_name=""):
        uid = f"uid_{uuid.uuid4().hex[:12]}"
        self.users[email.lower()] = {
            "uid": uid,
            "password": password,
            "display_name": display_name,
            "role": "citizen",
        }
        return SimpleNamespace(uid=uid, email_verified=False)

    def set_custom_user_claims(self, uid, claims):
        for u in self.users.values():
            if u["uid"] == uid:
                u["role"] = claims.get("role", u["role"])

    def verify_id_token(self, token):
        if token.startswith("fb:"):
            uid = token[3:]
            return {"uid": uid}
        raise ValueError("Invalid Firebase ID token")


@pytest.fixture(scope="session")
def app():
    return create_app("testing")


@pytest.fixture(scope="function")
def db(app, monkeypatch):
    """Provide a clean in-memory Firestore + Firebase Auth per test."""
    fake_db = FakeFirestoreClient()
    fake_auth = FakeFirebaseAuth()
    firebase_client.set_firestore_client(fake_db)
    monkeypatch.setattr(firebase_client, "get_auth", lambda: fake_auth)
    monkeypatch.setattr("app.services.auth_service.get_auth", lambda: fake_auth)
    monkeypatch.setattr("app.utils.decorators.get_auth", lambda: fake_auth)
    monkeypatch.setattr("app.routes.auth.get_auth", lambda: fake_auth)
    monkeypatch.setattr("app.routes.admin.get_auth", lambda: fake_auth)
    monkeypatch.setattr(
        AuthService,
        "_verify_firebase_password",
        classmethod(
            lambda cls, email, password: (
                fake_auth.users.get(email.lower(), {}).get("password") == password
            )
        ),
    )
    fake_db._fake_auth = fake_auth
    with app.app_context():
        yield fake_db
        fake_db.clear()
        firebase_client.set_firestore_client(None)


@pytest.fixture
def client(app):
    return app.test_client()


def _make_user(db, role: UserRole, username: str, password: str = "Test@1234"):
    email = f"{username}@test.com"
    fb_user = db._fake_auth.create_user(email=email, password=password, display_name=f"Test {role.value.title()}")
    db._fake_auth.set_custom_user_claims(fb_user.uid, {"role": role.value})
    now = datetime.now(timezone.utc)
    user = User(
        id=fb_user.uid,
        full_name=f"Test {role.value.title()}",
        email=email,
        username=username,
        role=role,
        status=AccountStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    db.collection("users").document(user.id).set(user.to_firestore())
    return user


@pytest.fixture
def citizen_user(db):
    return _make_user(db, UserRole.CITIZEN, "test_citizen")


@pytest.fixture
def admin_user(db):
    return _make_user(db, UserRole.ADMIN, "test_admin")


@pytest.fixture
def operator_user(db):
    return _make_user(db, UserRole.OPERATOR, "test_operator")


def login_as(client, identifier, password, role):
    return client.post(
        "/api/auth/login",
        json={"identifier": identifier, "password": password, "role": role},
    )
