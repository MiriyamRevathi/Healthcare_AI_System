"""Main entry point for the Healthcare Prediction & Resource Management app."""

from __future__ import annotations

import streamlit as st

from utils.auth import get_current_user
from utils.ui import action_card, configure_page, page_header, render_sidebar_user


def main() -> None:
    """Render the landing dashboard and route users to role-specific pages."""
    configure_page()

    page_header(
        "CareFlow AI",
        "A modern hospital management workspace for care coordination, clinical prediction, appointments, staffing, beds, and resources.",
        "Healthcare SaaS Platform",
    )

    current_user = get_current_user()
    if current_user:
        render_sidebar_user(current_user)
        st.success(f"Welcome back, {current_user['name']}.")
        st.write("Your role-specific workspace is ready in the sidebar.")
        return

    st.info("Sign in or register using the role-specific workspaces below.")

    cols = st.columns(3)
    with cols[0]:
        action_card(
            "Patient Workspace",
            "Track appointments, reports, records, predictions, resources, and care history.",
            "pages/1_Patient_Login.py",
            "Patient Login / Registration",
        )
    with cols[1]:
        action_card(
            "Doctor Workspace",
            "Manage patients, appointments, alerts, predictions, and treatment intelligence.",
            "pages/2_Doctor_Login.py",
            "Doctor Login / Registration",
        )
    with cols[2]:
        action_card(
            "Admin Command Center",
            "Monitor analytics, beds, staffing, resources, reports, and operational demand.",
            "pages/3_Admin_Login.py",
            "Admin Login",
        )


if __name__ == "__main__":
    main()
