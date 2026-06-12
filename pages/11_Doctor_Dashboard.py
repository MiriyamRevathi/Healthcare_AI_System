"""Doctor and appointment dashboard."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.appointments import (
    appointment_metrics,
    load_appointments,
    load_doctors,
    trend_counts,
    visible_appointments,
    workload_counts,
)
from utils.auth import require_authenticated
from utils.storage import load_json
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def main() -> None:
    """Render dashboard metrics and appointment visualizations."""
    configure_page("Doctor Dashboard", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    if user.get("role") not in {"doctor", "admin"}:
        st.error("Doctor Dashboard is available to doctors and admins only.")
        st.stop()

    page_header(
        "Doctor Dashboard",
        "Today’s patients, pending appointments, AI summaries, alerts, resource requests, bed requests, and clinical workload.",
        "Clinical Command",
    )

    metrics = appointment_metrics()
    today = date.today().isoformat()
    metric_cards(
        [
            ("Total Doctors", metrics["total_doctors"], "Registered clinicians"),
            ("Available Today", metrics["available_doctors_today"], "Ready for consults"),
            ("Appointments", metrics["total_appointments"], "Scheduled visits"),
            ("Pending", metrics["pending_appointments"], "Needs action"),
            ("Completed", metrics["completed_appointments"], "Closed visits"),
        ],
        columns=5,
    )

    doctors = load_doctors()
    appointments = visible_appointments(user) if user.get("role") != "admin" else load_appointments()
    todays_appointments = [item for item in appointments if item.get("appointment_date") == today]
    pending_appointments = [item for item in appointments if item.get("status") == "Pending"]
    patient_ids_today = {item.get("patient_user_id") for item in todays_appointments if item.get("patient_user_id")}

    predictions = load_json("predictions.json", default=[])
    prediction_rows = [item for item in predictions if isinstance(predictions, list) and item.get("prediction_type") == "disease_risk"]
    alerts_raw = load_json("emergency_alerts.json", default=[])
    active_alerts = [item for item in alerts_raw if isinstance(alerts_raw, list) and item.get("status") != "Resolved"]
    resources = load_json("resources.json", default={})
    resource_requests = resources.get("requests", []) if isinstance(resources, dict) else []
    beds = load_json("beds.json", default={})
    bed_requests = beds.get("requests", []) if isinstance(beds, dict) else []

    st.subheader("Clinical Snapshot")
    metric_cards(
        [
            ("Today's Patients", len(patient_ids_today), "Unique scheduled patients"),
            ("Pending Appointments", len(pending_appointments), "Approval queue"),
            ("Prediction Records", len(prediction_rows), "AI assessments"),
            ("Active Alerts", len(active_alerts), "Open clinical alerts"),
            ("Resource Requests", len([item for item in resource_requests if item.get("status") == "Pending"]), "Awaiting admin action"),
            ("Bed Requests", len([item for item in bed_requests if item.get("status") == "Pending"]), "Awaiting allocation"),
        ],
        columns=6,
    )

    action_cols = st.columns(4)
    with action_cols[0]:
        st.page_link("pages/12_Doctor_Profile_Management.py", label="Doctor registration / profile")
    with action_cols[1]:
        st.page_link("pages/14_Appointment_Management.py", label="Manage appointments")
    with action_cols[2]:
        st.page_link("pages/20_Resource_Management.py", label="Request resource")
    with action_cols[3]:
        st.page_link("pages/21_Bed_Management.py", label="Request bed")

    st.subheader("Appointment Trends")
    trends = trend_counts(appointments)
    if trends:
        trend_frame = pd.DataFrame(trends)
        st.plotly_chart(
            style_plotly_chart(px.line(trend_frame, x="appointment_date", y="count", markers=True, title="Appointments by Date")),
            use_container_width=True,
        )
    else:
        st.info("No appointment trend data available yet.")

    st.subheader("Doctor Workload")
    workload = workload_counts(load_appointments() if user.get("role") == "admin" else appointments)
    if workload:
        workload_frame = pd.DataFrame(workload)
        st.plotly_chart(
            style_plotly_chart(px.bar(workload_frame, x="doctor_name", y="appointments", title="Appointment Load by Doctor")),
            use_container_width=True,
        )
    else:
        st.info("No workload data available yet.")

    tabs = st.tabs(["Today's Patients", "Pending Appointments", "Prediction Summary", "Alerts", "Resource Requests", "Bed Requests", "Doctor Directory"])

    with tabs[0]:
        if todays_appointments:
            rows = [
                {
                    "Time": item.get("time_slot"),
                    "Patient": item.get("patient_name"),
                    "Status": item.get("status"),
                    "Reason": item.get("reason"),
                }
                for item in todays_appointments
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No appointments scheduled for today.")

    with tabs[1]:
        if pending_appointments:
            st.dataframe(pd.DataFrame(pending_appointments), use_container_width=True, hide_index=True)
        else:
            st.success("No pending appointment approvals.")

    with tabs[2]:
        risk_counts: dict[str, int] = {}
        disease_counts: dict[str, int] = {}
        for item in prediction_rows:
            for result in item.get("results", []):
                risk = str(result.get("risk_level", "Unknown"))
                disease = str(result.get("predicted_disease", "Unknown"))
                risk_counts[risk] = risk_counts.get(risk, 0) + 1
                disease_counts[disease] = disease_counts.get(disease, 0) + 1
        pred_cols = st.columns(2)
        with pred_cols[0]:
            risk_frame = pd.DataFrame([{"Risk Level": key, "Count": value} for key, value in risk_counts.items()])
            if not risk_frame.empty:
                st.plotly_chart(style_plotly_chart(px.pie(risk_frame, names="Risk Level", values="Count", title="Risk Distribution")), use_container_width=True)
            else:
                st.info("No prediction risk data yet.")
        with pred_cols[1]:
            disease_frame = pd.DataFrame([{"Disease": key, "Count": value} for key, value in disease_counts.items()])
            if not disease_frame.empty:
                st.plotly_chart(style_plotly_chart(px.bar(disease_frame, x="Disease", y="Count", title="Disease Prediction Summary")), use_container_width=True)
            else:
                st.info("No disease prediction data yet.")

    with tabs[3]:
        if active_alerts:
            st.dataframe(pd.DataFrame(active_alerts), use_container_width=True, hide_index=True)
        else:
            st.success("No active alerts.")

    with tabs[4]:
        visible_resource_requests = resource_requests if user.get("role") == "admin" else [
            item for item in resource_requests if item.get("requested_by") == user.get("id")
        ]
        if visible_resource_requests:
            st.dataframe(pd.DataFrame(visible_resource_requests), use_container_width=True, hide_index=True)
        else:
            st.info("No resource requests yet.")

    with tabs[5]:
        visible_bed_requests = bed_requests if user.get("role") == "admin" else [
            item for item in bed_requests if item.get("requested_by") == user.get("id")
        ]
        if visible_bed_requests:
            st.dataframe(pd.DataFrame(visible_bed_requests), use_container_width=True, hide_index=True)
        else:
            st.info("No bed requests yet.")

    with tabs[6]:
        if doctors:
            directory = [
                {
                    "Doctor ID": doctor.get("doctor_id"),
                    "Full Name": doctor.get("full_name"),
                    "Specialization": doctor.get("specialization"),
                    "Department": doctor.get("department"),
                    "Experience": doctor.get("experience_years"),
                    "Available Days": ", ".join(doctor.get("available_days", [])),
                }
                for doctor in doctors
            ]
            st.dataframe(pd.DataFrame(directory), use_container_width=True, hide_index=True)
        else:
            st.info("No doctor profiles have been created.")


main()
