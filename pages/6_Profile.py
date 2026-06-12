"""Authenticated profile page."""

from __future__ import annotations

import streamlit as st

from utils.auth import require_authenticated
from utils.patient_records import get_patient_for_user
from utils.ui import configure_page, render_sidebar_user


def main() -> None:
    """Render the current user's profile from session and JSON-backed records."""
    configure_page("Profile", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Profile")
    st.caption("Session-persistent account details for the signed-in user.")

    left, right = st.columns([1, 2])
    with left:
        st.metric("Role", user.get("role", "unknown").title())
        st.metric("Account", "Active")

    with right:
        st.subheader("Account Details")
        st.write(f"Name: {user.get('name', 'Not available')}")
        st.write(f"Email: {user.get('email', 'Not available')}")
        st.write(f"User ID: {user.get('id', 'Not available')}")

    if user.get("role") == "patient":
        profile = get_patient_for_user(user.get("id", ""))
        st.subheader("Patient Health Profile")
        if profile:
            st.json(profile)
        else:
            st.info("Complete the Patient Portal form to populate health profile details.")


main()
