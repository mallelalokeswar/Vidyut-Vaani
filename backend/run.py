"""
Application entry point (Firebase-backed).
"""
import os
from datetime import datetime, timezone

from app import create_app
from app.firebase_client import get_auth, get_db
from app.models.user import AccountStatus, User, UserRole
from app.services.auth_service import AuthService

app = create_app(os.getenv("FLASK_ENV", "development"))


def _seed_user(username: str, email: str, password: str, full_name: str, role: UserRole):
    if AuthService._find_user_by_field("username", username):
        print(f"{role.value.title()} already exists.")
        return
    fb_auth = get_auth()
    fb_user = fb_auth.create_user(email=email, password=password, display_name=full_name)
    fb_auth.set_custom_user_claims(fb_user.uid, {"role": role.value})
    now = datetime.now(timezone.utc)
    user = User(
        id=fb_user.uid,
        full_name=full_name,
        email=email,
        username=username,
        role=role,
        status=AccountStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    get_db().collection("users").document(user.id).set(user.to_firestore())
    print(f"{role.value.title()} user created: username={username}, email={email}")


@app.cli.command("seed-admin")
def seed_admin():
    """Create the initial admin account in Firebase Auth + Firestore."""
    with app.app_context():
        _seed_user(
            username="admin",
            email="admin@vidyutvaani.in",
            password="Admin@1234",
            full_name="System Administrator",
            role=UserRole.ADMIN,
        )


@app.cli.command("seed-operator")
def seed_operator():
    """Create a sample field operator account in Firebase Auth + Firestore."""
    with app.app_context():
        _seed_user(
            username="operator1",
            email="operator1@vidyutvaani.in",
            password="Operator@1234",
            full_name="Field Operator One",
            role=UserRole.OPERATOR,
        )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
