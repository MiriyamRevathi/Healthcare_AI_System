"""Master analytics dashboard page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.analytics_engine import (
    aggregate_bed_metrics,
    aggregate_patient_metrics,
    aggregate_prediction_metrics,
    aggregate_resource_metrics,
    aggregate_staff_metrics,
    dashboard_export_rows,
)
from utils.auth import require_authenticated
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def metric_frame(mapping: dict[str, object], key_name: str, value_name: str) -> pd.DataFrame:
    """Convert a mapping to a chart frame."""
    return pd.DataFrame([{key_name: key, value_name: value} for key, value in mapping.items()])


def gauge(value: float, title: str) -> go.Figure:
    """Create a utilization gauge."""
    return go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            title={"text": title},
            number={"suffix": "%"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "#0f766e"},
                "steps": [
                    {"range": [0, 50], "color": "#dcfce7"},
                    {"range": [50, 80], "color": "#fef3c7"},
                    {"range": [80, 100], "color": "#fee2e2"},
                ],
            },
        )
    )


def render_common_charts(user: dict[str, str]) -> None:
    """Render role-aware shared analytics charts."""
    patient = aggregate_patient_metrics(user)
    prediction = aggregate_prediction_metrics(user)
    resource = aggregate_resource_metrics(user)
    bed = aggregate_bed_metrics(user)
    staff = aggregate_staff_metrics(user)

    st.subheader("KPI Overview")
    metric_cards(
        [
            ("Patients", patient["total_patients"], "Active care records"),
            ("Doctors", patient["total_doctors"], "Clinical capacity"),
            ("Appointments", patient["total_appointments"], "Scheduled visits"),
            ("Predictions", prediction["total_predictions"], "AI assessments"),
            ("Reports", prediction["total_reports"], "Analyzed files"),
        ],
        columns=5,
    )

    gauge_cols = st.columns(3)
    with gauge_cols[0]:
        st.plotly_chart(
            gauge(float(resource["metrics"].get("utilization_percent", 0)), "Resource Utilization"),
            use_container_width=True,
        )
    with gauge_cols[1]:
        st.plotly_chart(
            gauge(float(bed["statistics"].get("occupancy_percent", 0)), "Bed Occupancy"),
            use_container_width=True,
        )
    with gauge_cols[2]:
        active_staff = float(staff["statistics"].get("active_staff", 0) or 0)
        total_staff = float(staff["statistics"].get("total_staff", 0) or 0)
        staff_utilization = round((active_staff / total_staff) * 100, 2) if total_staff else 0
        st.plotly_chart(gauge(staff_utilization, "Staff Utilization"), use_container_width=True)

    chart_cols = st.columns(2)
    with chart_cols[0]:
        disease_frame = metric_frame(prediction["disease_distribution"], "Disease", "Count")
        if not disease_frame.empty:
            st.plotly_chart(style_plotly_chart(px.pie(disease_frame, names="Disease", values="Count", title="Disease Distribution")), use_container_width=True)
        else:
            st.info("No disease prediction data yet.")

    with chart_cols[1]:
        appointment_frame = metric_frame(patient["appointment_status"], "Status", "Count")
        if not appointment_frame.empty:
            st.plotly_chart(style_plotly_chart(px.bar(appointment_frame, x="Status", y="Count", title="Appointment Statistics")), use_container_width=True)
        else:
            st.info("No appointment data yet.")

    trend_cols = st.columns(2)
    with trend_cols[0]:
        recovery_frame = pd.DataFrame(prediction["recovery_trends"])
        if not recovery_frame.empty:
            st.plotly_chart(
                style_plotly_chart(px.line(
                    recovery_frame,
                    x="Date",
                    y=["Recovery Probability", "Readmission Risk"],
                    markers=True,
                    title="Recovery Probability Trends",
                )),
                use_container_width=True,
            )
        else:
            st.info("No outcome trend data yet.")

    with trend_cols[1]:
        treatment_frame = pd.DataFrame(prediction["treatment_trends"])
        if not treatment_frame.empty:
            st.plotly_chart(
                style_plotly_chart(px.bar(treatment_frame, x="Disease", y="Recommendations", title="Treatment Recommendation Trends")),
                use_container_width=True,
            )
        else:
            st.info("No treatment recommendation data yet.")

    report_frame = metric_frame(prediction["report_status"], "Report Status", "Count")
    if not report_frame.empty:
        st.subheader("Report Analysis Statistics")
        st.plotly_chart(style_plotly_chart(px.bar(report_frame, x="Report Status", y="Count", title="OCR Report Analysis")), use_container_width=True)


def render_admin_dashboard(user: dict[str, str]) -> None:
    """Render full-system admin analytics."""
    render_common_charts(user)
    resource = aggregate_resource_metrics(user)
    bed = aggregate_bed_metrics(user)
    staff = aggregate_staff_metrics(user)

    st.subheader("Operational Detail")
    detail_cols = st.columns(3)
    with detail_cols[0]:
        st.markdown("#### Resources")
        st.dataframe(pd.DataFrame(resource["resources"]), use_container_width=True, hide_index=True)
    with detail_cols[1]:
        st.markdown("#### Beds")
        st.dataframe(pd.DataFrame(bed["beds"]), use_container_width=True, hide_index=True)
    with detail_cols[2]:
        st.markdown("#### Staff")
        shifts = pd.DataFrame(staff["shifts"])
        if not shifts.empty:
            st.dataframe(shifts, use_container_width=True, hide_index=True)
        else:
            st.info("No staff shifts available.")


def render_doctor_dashboard(user: dict[str, str]) -> None:
    """Render department-facing doctor analytics."""
    render_common_charts(user)
    prediction = aggregate_prediction_metrics(user)
    patient = aggregate_patient_metrics(user)

    st.subheader("Doctor Analytics Detail")
    cols = st.columns(2)
    with cols[0]:
        metric_cards(
            [
                ("Assigned Patients", patient["assigned_patients"], "Under your care"),
                ("Appointments", patient["total_appointments"], "Visible schedule"),
            ],
            columns=2,
        )
    with cols[1]:
        risk_frame = metric_frame(prediction["risk_distribution"], "Risk Level", "Count")
        if not risk_frame.empty:
            st.plotly_chart(style_plotly_chart(px.pie(risk_frame, names="Risk Level", values="Count", title="Disease Prediction Summary")), use_container_width=True)
        else:
            st.info("No prediction summary available.")


def render_patient_dashboard(user: dict[str, str]) -> None:
    """Render personal patient analytics."""
    render_common_charts(user)
    prediction = aggregate_prediction_metrics(user)
    patient = aggregate_patient_metrics(user)

    st.subheader("My Health History")
    if patient["patients"]:
        st.dataframe(pd.DataFrame(patient["patients"]), use_container_width=True, hide_index=True)
    else:
        st.info("No patient record found.")

    st.subheader("My Appointment History")
    if patient["appointments"]:
        st.dataframe(pd.DataFrame(patient["appointments"]), use_container_width=True, hide_index=True)
    else:
        st.info("No appointments found.")

    st.subheader("My Prediction and Care History")
    metric_cards(
        [
            ("Disease Predictions", prediction["total_predictions"], "Risk screens"),
            ("Outcome Predictions", prediction["total_outcomes"], "Recovery forecasts"),
            ("Treatment Recommendations", prediction["total_recommendations"], "Care suggestions"),
        ],
        columns=3,
    )


def main() -> None:
    """Render the master analytics dashboard."""
    configure_page("Master Analytics Dashboard", allowed_roles={"admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Master Analytics Dashboard",
        "Centralized analytics across patients, predictions, resources, beds, reports, staff, and appointments.",
        f"{user.get('role', 'user').title()} Analytics",
    )

    if user.get("role") == "admin":
        render_admin_dashboard(user)
    elif user.get("role") == "doctor":
        render_doctor_dashboard(user)
    elif user.get("role") == "patient":
        render_patient_dashboard(user)

    export_rows = dashboard_export_rows(user)
    export_frame = pd.DataFrame(export_rows)
    st.download_button(
        "Export Dashboard Data to CSV",
        data=export_frame.to_csv(index=False),
        file_name=f"{user.get('role', 'user')}_analytics_dashboard.csv",
        mime="text/csv",
    )


main()
