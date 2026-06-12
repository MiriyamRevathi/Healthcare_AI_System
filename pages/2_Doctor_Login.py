"""Doctor login and clinical review workspace."""

from __future__ import annotations

import streamlit as st

from utils.auth import get_current_user, login_form, require_role, signup_form
from utils.storage import load_json
from utils.ui import action_card, configure_page, page_header, render_sidebar_user


ROLE = "doctor"


def render_doctor_workspace() -> None:
    """Render doctor-facing patient review screens."""
    user = require_role(ROLE)
    render_sidebar_user(user)

    page_header(
        "Doctor Portal",
        "Review patient profiles, manage appointments, monitor alerts, and act on prediction-ready clinical data.",
        "Doctor UI",
    )

    quick_cols = st.columns(3)
    with quick_cols[0]:
        action_card("Clinical Dashboard", "Track appointment volume, availability, and care team workload.", "pages/11_Doctor_Dashboard.py", "Open Doctor Dashboard")
    with quick_cols[1]:
        action_card("Patient Management", "Review patient records, reports, predictions, and history.", "pages/7_Patient_Dashboard.py", "Manage Patients")
    with quick_cols[2]:
        action_card("Appointments", "Approve, reject, complete, and monitor scheduled visits.", "pages/14_Appointment_Management.py", "Manage Appointments")

    patients = load_json("patients.json", default=[])
    if not patients:
        st.info("No patient profiles have been submitted yet.")
    else:
        st.dataframe(patients, use_container_width=True)

    predictions = load_json("predictions.json", default=[])
    st.subheader("Prediction Records")
    if predictions:
        st.dataframe(predictions, use_container_width=True)
    else:
        st.info("Prediction records will appear here once models are connected.")


def main() -> None:
    configure_page("Doctor Login", allowed_roles={"doctor"}, allow_unauthenticated=True)

    current_user = get_current_user()
    if current_user and current_user.get("role") == ROLE:
        render_doctor_workspace()
        return

    page_header("Doctor Access", "Register or sign in to review patients, appointments, alerts, and clinical predictions.", "Secure Access")
    tab_login, tab_signup = st.tabs(["Login", "Create doctor account"])
    with tab_login:
        login_form(ROLE)
    with tab_signup:
        signup_form(ROLE)


main()
