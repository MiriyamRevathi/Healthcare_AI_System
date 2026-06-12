"""Patient management dashboard."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.patient_records import patient_statistics, visible_patients
from utils.storage import load_json
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def _patient_rows(filename: str, user_id: str, owner_keys: set[str]) -> list[dict[str, object]]:
    """Load rows owned by the logged-in patient."""
    rows = load_json(filename, default=[])
    if not isinstance(rows, list):
        return []
    return [row for row in rows if any(row.get(key) == user_id for key in owner_keys)]


def _download_table(label: str, rows: list[dict[str, object]], filename: str) -> None:
    """Render a CSV export button for visible dashboard data."""
    frame = pd.DataFrame(rows)
    st.download_button(
        label,
        data=frame.to_csv(index=False),
        file_name=filename,
        mime="text/csv",
        disabled=frame.empty,
        use_container_width=True,
    )


def main() -> None:
    """Render a professional patient management dashboard."""
    configure_page("Patient Dashboard", allowed_roles={"patient"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Patient Dashboard",
        "Your care timeline, AI predictions, appointments, treatment recommendations, reports, and urgent alerts in one place.",
        "Personal Care Hub",
    )

    today = date.today().isoformat()
    user_id = str(user.get("id", ""))
    records = visible_patients(user)
    stats = patient_statistics(records)
    appointments = _patient_rows("appointments.json", user_id, {"patient_user_id"})
    upcoming = [item for item in appointments if str(item.get("appointment_date", "")) >= today and item.get("status") != "Cancelled"]
    predictions = _patient_rows("predictions.json", user_id, {"created_by"})
    disease_predictions = [item for item in predictions if item.get("prediction_type") == "disease_risk"]
    outcomes = _patient_rows("outcomes.json", user_id, {"created_by"})
    recommendations = _patient_rows("treatment_recommendations.json", user_id, {"patient_user_id"})
    reports = _patient_rows("report_analysis.json", user_id, {"uploaded_by"})
    alert_rows = load_json("emergency_alerts.json", default=[])
    alert_source = alert_rows if isinstance(alert_rows, list) else []
    alerts = [
        item
        for item in alert_source
        if item.get("patient_user_id") in {user_id, "", None} and item.get("status") != "Resolved"
    ]

    metric_cards(
        [
            ("Upcoming Visits", len(upcoming), "Appointments scheduled"),
            ("Disease Predictions", len(disease_predictions), "AI risk screens"),
            ("Outcome Forecasts", len(outcomes), "Recovery and stay estimates"),
            ("Treatment Plans", len(recommendations), "Decision-support recommendations"),
            ("Active Alerts", len(alerts), "Needs attention"),
        ],
        columns=5,
    )

    quick_cols = st.columns(4)
    with quick_cols[0]:
        st.page_link("pages/13_Appointment_Booking.py", label="Book appointment")
    with quick_cols[1]:
        st.page_link("pages/15_Disease_Prediction.py", label="Run disease prediction")
    with quick_cols[2]:
        st.page_link("pages/19_Medical_Report_Analysis.py", label="Upload medical report")
    with quick_cols[3]:
        st.page_link("pages/24_Reporting.py", label="Download reports")

    if alerts:
        st.error(f"{len(alerts)} active emergency alert(s) are visible on your account.")

    chart_cols = st.columns(2)
    with chart_cols[0]:
        risk_counts: dict[str, int] = {}
        for prediction in disease_predictions:
            for result in prediction.get("results", []):
                risk = str(result.get("risk_level", "Unknown"))
                risk_counts[risk] = risk_counts.get(risk, 0) + 1
        if risk_counts:
            risk_frame = pd.DataFrame([{"Risk Level": key, "Count": value} for key, value in risk_counts.items()])
            st.plotly_chart(
                style_plotly_chart(px.pie(risk_frame, names="Risk Level", values="Count", title="Disease Risk Summary")),
                use_container_width=True,
            )
        else:
            st.info("No disease predictions yet. Start with the Disease Prediction page.")

    with chart_cols[1]:
        appointment_frame = pd.DataFrame(appointments)
        if not appointment_frame.empty and "appointment_date" in appointment_frame.columns:
            trend = appointment_frame.groupby("appointment_date").size().reset_index(name="Appointments")
            st.plotly_chart(
                style_plotly_chart(px.line(trend, x="appointment_date", y="Appointments", markers=True, title="Appointment History")),
                use_container_width=True,
            )
        else:
            st.info("No appointment history yet. Book your first visit from the Appointments page.")

    tabs = st.tabs(["Appointments", "Predictions", "Outcomes", "Treatment Plans", "OCR Reports", "Alerts", "Profile Snapshot"])

    with tabs[0]:
        st.subheader("Upcoming Appointments")
        if upcoming:
            rows = [
                {
                    "Date": item.get("appointment_date"),
                    "Time": item.get("time_slot"),
                    "Doctor": item.get("doctor_name"),
                    "Status": item.get("status"),
                    "Reason": item.get("reason"),
                }
                for item in upcoming
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            _download_table("Export appointments", rows, "my_appointments.csv")
        else:
            st.info("No upcoming appointments. Use the booking action above when you are ready.")

    with tabs[1]:
        if disease_predictions:
            rows = [
                {
                    "Date": item.get("created_at"),
                    "Disease": result.get("predicted_disease"),
                    "Probability": result.get("probability_score"),
                    "Risk Level": result.get("risk_level"),
                }
                for item in disease_predictions
                for result in item.get("results", [])
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            _download_table("Export predictions", rows, "my_disease_predictions.csv")
        else:
            st.info("No disease prediction history yet.")

    with tabs[2]:
        if outcomes:
            rows = [
                {
                    "Date": item.get("created_at"),
                    "Recovery Probability": item.get("result", {}).get("recovery_probability"),
                    "ICU Requirement": item.get("result", {}).get("icu_requirement"),
                    "Readmission Risk": item.get("result", {}).get("readmission_risk"),
                    "Expected Stay": item.get("result", {}).get("expected_stay"),
                }
                for item in outcomes
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            _download_table("Export outcomes", rows, "my_outcome_predictions.csv")
        else:
            st.info("No outcome predictions yet.")

    with tabs[3]:
        if recommendations:
            rows = [
                {
                    "Date": item.get("created_at"),
                    "Disease": item.get("disease"),
                    "Specialist": item.get("recommendations", {}).get("specialist"),
                    "Follow Up": item.get("recommendations", {}).get("follow_up"),
                    "Doctor Notes": item.get("doctor_notes", ""),
                }
                for item in recommendations
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            _download_table("Export treatment plans", rows, "my_treatment_plans.csv")
        else:
            st.info("No treatment recommendations yet.")

    with tabs[4]:
        if reports:
            rows = [
                {
                    "Date": item.get("created_at"),
                    "File": item.get("file_name"),
                    "Status": item.get("analysis", {}).get("overall_status"),
                    "Alerts": "; ".join(item.get("analysis", {}).get("risk_alerts", [])),
                }
                for item in reports
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            _download_table("Export report analysis", rows, "my_report_analysis.csv")
        else:
            st.info("No OCR report analysis yet.")

    with tabs[5]:
        if alerts:
            st.dataframe(pd.DataFrame(alerts), use_container_width=True, hide_index=True)
            _download_table("Export emergency alerts", alerts, "my_emergency_alerts.csv")
        else:
            st.success("No active emergency alerts.")

    with tabs[6]:
        metric_cards(
            [
                ("Patient Records", stats["total"], "Visible record count"),
                ("Average Age", stats["average_age"], "Profile signal"),
                ("Allergy Flags", stats["with_allergies"], "Reported allergies"),
                ("Uploaded Records", stats["with_reports"], "Record attachments"),
            ],
            columns=4,
        )
        if records:
            st.dataframe(pd.DataFrame(records), use_container_width=True, hide_index=True)
        else:
            st.info("Your patient profile record has not been created yet.")


main()
