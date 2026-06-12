"""Patient login and starter workspace."""

from __future__ import annotations

import streamlit as st

from utils.auth import get_current_user, login_form, require_role, signup_form
from utils.ui import action_card, configure_page, metric_cards, page_header, render_sidebar_user


ROLE = "patient"


def render_patient_workspace() -> None:
    """Render patient-facing forms backed by JSON storage."""
    user = require_role(ROLE)
    render_sidebar_user(user)

    page_header(
        "Patient Portal",
        "Manage your personal health dashboard, appointments, reports, prediction requests, and care updates.",
        "Patient UI",
    )

    metric_cards(
        [
            ("Access", "Patient", "Personal care workspace"),
            ("Records", "Private", "Manage your own profile"),
            ("Updates", "Guided", "Edit approved care fields"),
        ],
        columns=3,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        action_card("Health Dashboard", "Review care metrics, records, and appointment history.", "pages/7_Patient_Dashboard.py", "Open Dashboard")
    with col2:
        action_card("Reports", "Open uploaded reports and clinical record summaries.", "pages/9_View_Patient_Records.py", "View My Record")
    with col3:
        action_card("Predictions", "Run disease, outcome, and care recommendation tools.", "pages/4_Prediction.py", "Open Predictions")


def main() -> None:
    configure_page("Patient Login", allowed_roles={"patient"}, allow_unauthenticated=True)

    current_user = get_current_user()
    if current_user and current_user.get("role") == ROLE:
        render_patient_workspace()
        return

    page_header("Patient Access", "Register or sign in to manage your health profile, appointments, reports, and prediction history.", "Secure Access")
    tab_login, tab_signup = st.tabs(["Login", "Create patient account"])
    with tab_login:
        login_form(ROLE)
    with tab_signup:
        signup_form(ROLE)


main()
