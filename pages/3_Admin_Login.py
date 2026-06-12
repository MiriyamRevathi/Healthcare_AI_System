"""Admin login and resource management workspace."""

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
from utils.auth import BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD, get_current_user, login_form, require_role
from utils.storage import load_json
from utils.ui import action_card, configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


ROLE = "admin"


def gauge(value: float, title: str) -> go.Figure:
    """Create a compact utilization gauge."""
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            title={"text": title},
            number={"suffix": "%"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "#0e7490"},
                "steps": [
                    {"range": [0, 60], "color": "#dcfce7"},
                    {"range": [60, 85], "color": "#fef3c7"},
                    {"range": [85, 100], "color": "#fee2e2"},
                ],
            },
        )
    )
    return style_plotly_chart(fig)


def render_admin_workspace() -> None:
    """Render admin-facing user and resource management screens."""
    user = require_role(ROLE)
    render_sidebar_user(user)

    page_header(
        "Admin Command Center",
        "Manage analytics, resources, beds, staff, users, reports, and hospital operations from one workspace.",
        "Admin UI",
    )

    patient = aggregate_patient_metrics(user)
    prediction = aggregate_prediction_metrics(user)
    resource = aggregate_resource_metrics(user)
    bed = aggregate_bed_metrics(user)
    staff = aggregate_staff_metrics(user)
    alerts = load_json("emergency_alerts.json", default=[])
    active_alerts = [item for item in alerts if isinstance(alerts, list) and item.get("status") != "Resolved"]
    staff_total = int(staff["statistics"].get("total_staff", 0) or 0)
    staff_active = int(staff["statistics"].get("active_staff", 0) or 0)
    staff_utilization = round((staff_active / staff_total) * 100, 2) if staff_total else 0

    metric_cards(
        [
            ("Total Patients", patient["total_patients"], "Records in care system"),
            ("Total Doctors", patient["total_doctors"], "Clinical profiles"),
            ("Appointments", patient["total_appointments"], "System-wide schedule"),
            ("Resource Utilization", f"{resource['metrics'].get('utilization_percent', 0)}%", "Allocated inventory"),
            ("Bed Occupancy", f"{bed['statistics'].get('occupancy_percent', 0)}%", "Occupied beds"),
            ("Staff Utilization", f"{staff_utilization}%", "Active staff coverage"),
            ("Predictions", prediction["total_predictions"], "Disease risk screens"),
            ("Active Alerts", len(active_alerts), "Open emergency alerts"),
        ],
        columns=4,
    )

    quick_cols = st.columns(4)
    with quick_cols[0]:
        action_card("Analytics", "Monitor system health, appointments, predictions, beds, and reports.", "pages/23_Master_Analytics_Dashboard.py", "Open Analytics")
    with quick_cols[1]:
        action_card("Resources", "Manage inventory, allocations, requests, and low-stock signals.", "pages/20_Resource_Management.py", "Manage Resources")
    with quick_cols[2]:
        action_card("Beds", "Track occupancy, assignments, transfers, and bed demand.", "pages/21_Bed_Management.py", "Manage Beds")
    with quick_cols[3]:
        action_card("Staff", "Plan staffing levels, shifts, and department coverage.", "pages/22_Staff_Scheduling.py", "Manage Staff")

    st.subheader("Operational Utilization")
    gauge_cols = st.columns(3)
    with gauge_cols[0]:
        st.plotly_chart(gauge(float(resource["metrics"].get("utilization_percent", 0)), "Resource Utilization"), use_container_width=True)
    with gauge_cols[1]:
        st.plotly_chart(gauge(float(bed["statistics"].get("occupancy_percent", 0)), "Bed Occupancy"), use_container_width=True)
    with gauge_cols[2]:
        st.plotly_chart(gauge(float(staff_utilization), "Staff Utilization"), use_container_width=True)

    chart_cols = st.columns(2)
    with chart_cols[0]:
        disease_frame = pd.DataFrame(
            [{"Disease": key, "Count": value} for key, value in prediction["disease_distribution"].items()]
        )
        if not disease_frame.empty:
            st.plotly_chart(style_plotly_chart(px.bar(disease_frame, x="Disease", y="Count", title="Prediction Statistics")), use_container_width=True)
        else:
            st.info("No prediction statistics available yet.")
    with chart_cols[1]:
        alert_frame = pd.DataFrame(
            [{"Level": item.get("level", "Unknown"), "Count": 1} for item in alerts if isinstance(alerts, list)]
        )
        if not alert_frame.empty:
            alert_summary = alert_frame.groupby("Level", as_index=False)["Count"].sum()
            st.plotly_chart(style_plotly_chart(px.pie(alert_summary, names="Level", values="Count", title="Alert Statistics")), use_container_width=True)
        else:
            st.info("No alert statistics available yet.")

    users = load_json("users.json", default=[])
    st.subheader("Registered Users")
    public_users = [{key: value for key, value in item.items() if key != "password_hash"} for item in users]
    st.dataframe(public_users, use_container_width=True)

    export_frame = pd.DataFrame(dashboard_export_rows(user))
    st.download_button(
        "Export Admin Dashboard CSV",
        data=export_frame.to_csv(index=False),
        file_name="admin_dashboard_export.csv",
        mime="text/csv",
        use_container_width=True,
    )

    st.subheader("Hospital Resources")
    st.info("Use the Resource Management module for full CRUD, allocation, release, requests, alerts, and analytics.")


def main() -> None:
    configure_page("Admin Login", allowed_roles={"admin"}, allow_unauthenticated=True)

    current_user = get_current_user()
    if current_user and current_user.get("role") == ROLE:
        render_admin_workspace()
        return

    page_header("Admin Login", "Administrative access is restricted to provisioned hospital accounts.", "Secure Access")
    st.info(
        "First-run admin account: "
        f"{BOOTSTRAP_ADMIN_EMAIL} / {BOOTSTRAP_ADMIN_PASSWORD}. "
        "Change this account after initial setup."
    )
    login_form(ROLE)


main()
