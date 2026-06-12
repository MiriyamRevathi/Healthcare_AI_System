"""Doctor and admin appointment management."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.appointments import (
    APPOINTMENT_STATUSES,
    delete_appointment,
    load_appointments,
    trend_counts,
    update_appointment,
    visible_appointments,
    workload_counts,
)
from utils.auth import require_authenticated
from utils.ui import configure_page, page_header, render_sidebar_user, style_plotly_chart


def main() -> None:
    """Render appointment approval, completion, deletion, and analytics workflows."""
    configure_page("Appointment Management", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Appointment Management",
        "Approve, reject, complete, analyze, or delete appointments based on role access.",
        "Appointments",
    )

    if user.get("role") == "patient":
        st.subheader("My Appointments")
        appointments = visible_appointments(user)
        if appointments:
            st.dataframe(pd.DataFrame(appointments), use_container_width=True, hide_index=True)
        else:
            st.info("No appointments found.")
        return

    appointments = visible_appointments(user)
    today = date.today().isoformat()
    if user.get("role") == "doctor":
        st.subheader("Today's Appointments")
        today_appointments = [item for item in appointments if item.get("appointment_date") == today]
        if today_appointments:
            st.dataframe(pd.DataFrame(today_appointments), use_container_width=True, hide_index=True)
        else:
            st.info("No appointments scheduled for today.")
    else:
        st.subheader("All Appointments")

    status_filter = st.selectbox("Filter by status", ["All", *APPOINTMENT_STATUSES])
    filtered = appointments if status_filter == "All" else [item for item in appointments if item.get("status") == status_filter]
    if not filtered:
        st.info("No appointments match the current filter.")
    else:
        st.dataframe(pd.DataFrame(filtered), use_container_width=True, hide_index=True)

    if filtered:
        options = {
            f"{item.get('patient_name')} with {item.get('doctor_name')} - {item.get('appointment_date')} {item.get('time_slot')}": item
            for item in filtered
        }
        selected = options[st.selectbox("Select appointment", list(options))]

        if user.get("role") == "doctor":
            action = st.radio("Doctor Action", ["Approve", "Reject", "Mark Completed"], horizontal=True)
            rejection_reason = ""
            if action == "Reject":
                rejection_reason = st.text_area("Rejection Reason")
            if st.button("Apply Appointment Action", type="primary"):
                status = {"Approve": "Approved", "Reject": "Rejected", "Mark Completed": "Completed"}[action]
                update_appointment(str(selected["id"]), {"status": status, "rejection_reason": rejection_reason.strip()}, user)
                st.success("Appointment updated.")
                st.rerun()

        if user.get("role") == "admin":
            admin_status = st.selectbox("Set Appointment Status", APPOINTMENT_STATUSES, index=APPOINTMENT_STATUSES.index(str(selected.get("status"))))
            if st.button("Update Status", type="primary"):
                update_appointment(str(selected["id"]), {"status": admin_status}, user)
                st.success("Appointment status updated.")
                st.rerun()
            st.divider()
            confirm = st.checkbox("Confirm appointment deletion")
            if st.button("Delete Appointment", disabled=not confirm):
                delete_appointment(str(selected["id"]), user)
                st.success("Appointment deleted.")
                st.rerun()

    if user.get("role") == "admin":
        st.subheader("Appointment Analytics")
        all_appointments = load_appointments()
        trend_data = trend_counts(all_appointments)
        workload_data = workload_counts(all_appointments)
        if trend_data:
            st.plotly_chart(
                style_plotly_chart(px.line(pd.DataFrame(trend_data), x="appointment_date", y="count", markers=True, title="Appointment Trends")),
                use_container_width=True,
            )
        if workload_data:
            st.plotly_chart(
                style_plotly_chart(px.bar(pd.DataFrame(workload_data), x="doctor_name", y="appointments", title="Doctor Workload")),
                use_container_width=True,
            )


main()
