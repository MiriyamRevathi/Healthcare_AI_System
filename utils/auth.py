"""Role-based authentication helpers using JSON file storage."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import bcrypt
import streamlit as st

from utils.constants import VALID_ROLES
from utils.storage import load_json, save_json


SESSION_USER_KEY = "current_user"
BOOTSTRAP_ADMIN_EMAIL = "admin@healthcare.local"
BOOTSTRAP_ADMIN_PASSWORD = "Admin@12345"


def hash_password(password: str) -> str:
    """Create a bcrypt password hash."""
    password_bytes = password.encode("utf-8")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not stored_hash.startswith("$2"):
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
    except ValueError:
        return False


def get_users() -> list[dict[str, str]]:
    """Load all user records."""
    return load_json("users.json", default=[])


def find_user(email: str, role: str) -> dict[str, str] | None:
    """Find a user by email and role."""
    normalized_email = email.strip().lower()
    return next(
        (
            user
            for user in get_users()
            if user.get("email") == normalized_email and user.get("role") == role
        ),
        None,
    )


def create_user(name: str, email: str, password: str, role: str) -> dict[str, str]:
    """Create a role-specific user in JSON storage."""
    if role not in VALID_ROLES:
        raise ValueError(f"Unsupported role: {role}")
    if role == "admin":
        raise ValueError("Admin accounts must be provisioned by an existing administrator.")
    if find_user(email, role):
        raise ValueError("An account with this email already exists for this role.")

    users = get_users()
    user = {
        "id": str(uuid4()),
        "name": name.strip(),
        "email": email.strip().lower(),
        "role": role,
        "password_hash": hash_password(password),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    users.append(user)
    save_json("users.json", users)
    return user


def ensure_bootstrap_admin() -> None:
    """Create a first-run admin account if no admin exists."""
    users = get_users()
    if any(user.get("role") == "admin" for user in users):
        return

    users.append(
        {
            "id": str(uuid4()),
            "name": "System Administrator",
            "email": BOOTSTRAP_ADMIN_EMAIL,
            "role": "admin",
            "password_hash": hash_password(BOOTSTRAP_ADMIN_PASSWORD),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_json("users.json", users)


def public_user(user: dict[str, str]) -> dict[str, str]:
    """Return a session-safe user dictionary."""
    return {key: value for key, value in user.items() if key != "password_hash"}


def authenticate(email: str, password: str, role: str) -> dict[str, str] | None:
    """Authenticate a user for a specific role."""
    user = find_user(email, role)
    if not user or not verify_password(password, user.get("password_hash", "")):
        return None
    return public_user(user)


def login(user: dict[str, str]) -> None:
    """Store the current user in Streamlit session state."""
    st.session_state[SESSION_USER_KEY] = user


def logout() -> None:
    """Clear the current user from Streamlit session state."""
    st.session_state.pop(SESSION_USER_KEY, None)


def get_current_user() -> dict[str, str] | None:
    """Return the current session user."""
    return st.session_state.get(SESSION_USER_KEY)


def require_authenticated() -> dict[str, str]:
    """Stop rendering unless a user is authenticated."""
    user = get_current_user()
    if not user:
        st.warning("Please sign in from a role-specific login page.")
        st.stop()
    return user


def require_role(role: str) -> dict[str, str]:
    """Stop rendering unless the active user has the required role."""
    user = require_authenticated()
    if user.get("role") != role:
        st.error(f"This page requires a {role} account.")
        st.stop()
    return user


def require_any_role(roles: set[str]) -> dict[str, str]:
    """Stop rendering unless the active user has one of the allowed roles."""
    user = require_authenticated()
    if user.get("role") not in roles:
        allowed = ", ".join(sorted(role.title() for role in roles))
        st.error(f"This page requires one of these roles: {allowed}.")
        st.stop()
    return user


def login_form(role: str) -> None:
    """Render a login form for the given role."""
    if role == "admin":
        ensure_bootstrap_admin()

    with st.form(f"{role}_login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")

    if submitted:
        user = authenticate(email, password, role)
        if not user:
            st.error("Invalid email or password.")
            return
        login(user)
        st.success("Login successful.")
        st.rerun()


def signup_form(role: str) -> None:
    """Render a starter signup form for the given role."""
    if role == "admin":
        st.info("Admin registration is disabled. Use an existing administrator account.")
        return

    with st.form(f"{role}_signup_form"):
        name = st.text_input("Full name")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Create account")

    if submitted:
        if not name.strip() or not email.strip() or len(password) < 8:
            st.error("Name, email, and a password of at least 8 characters are required.")
            return
        try:
            user = create_user(name, email, password, role)
        except ValueError as exc:
            st.error(str(exc))
            return
        login(public_user(user))
        st.success("Account created.")
        st.rerun()
