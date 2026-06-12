"""Emergency alert system page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.emergency_engine import (
    create_vital_alerts,
    generate_alerts_from_ocr,
    generate_alerts_from_outcomes,
    get_alert_statistics,
    resolve_alert,
    visible_alerts,
)
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def alert_label(alert: dict[str, object]) -> str:
    """Return a readable alert select label."""
    return f"{alert.get('patient_name')} - {alert.get('level')} - {alert.get('trigger')} - {alert.get('created_at')}"


def render_metrics(user: dict[str, str]) -> None:
    """Render alert metrics and charts."""
    stats = get_alert_statistics(user)
    metric_cards(
        [
            ("Total Alerts", stats["total_alerts"], "All detected signals"),
            ("Active Alerts", stats["active_alerts"], "Needs follow-up"),
            ("Critical Alerts", stats["critical_alerts"], "Highest priority"),
            ("Resolution Rate", f"{stats['resolution_rate']}%", "Closed alert ratio"),
        ]
    )

    chart_cols = st.columns(3)
    with chart_cols[0]:
        level_rows = [{"Level": key, "Count": value} for key, value in stats["by_level"].items()]
        if level_rows:
            st.plotly_chart(style_plotly_chart(px.pie(pd.DataFrame(level_rows), names="Level", values="Count", title="Alert Distribution")), use_container_width=True)
    with chart_cols[1]:
        status_rows = [{"Status": key, "Count": value} for key, value in stats["by_status"].items()]
        if status_rows:
            st.plotly_chart(style_plotly_chart(px.bar(pd.DataFrame(status_rows), x="Status", y="Count", title="Alert Resolution Metrics")), use_container_width=True)
    with chart_cols[2]:
        trend_rows = stats["critical_trends"]
        if trend_rows:
            st.plotly_chart(style_plotly_chart(px.line(pd.DataFrame(trend_rows), x="Date", y="Critical Alerts", markers=True, title="Critical Alerts Trend")), use_container_width=True)
        else:
            st.info("No critical alert trend data yet.")


def render_vital_alert_form(user: dict[str, str]) -> None:
    """Render alert creation from vital signs."""
    if user.get("role") not in {"doctor", "admin"}:
        return

    st.subheader("Create Vital Sign Alert")
    with st.form("vital_alert_form"):
        patient_user_id = st.text_input("Patient User ID")
        patient_name = st.text_input("Patient Name")
        oxygen_saturation = st.number_input("Oxygen Saturation", min_value=0.0, max_value=100.0, value=96.0)
        heart_rate = st.number_input("Heart Rate", min_value=0, max_value=250, value=80)
        systolic_bp = st.number_input("Systolic Blood Pressure", min_value=40, max_value=260, value=120)
        diastolic_bp = st.number_input("Diastolic Blood Pressure", min_value=20, max_value=180, value=80)
        submitted = st.form_submit_button("Evaluate and Create Alerts", type="primary")

    if submitted:
        created = create_vital_alerts(
            patient_user_id,
            patient_name,
            oxygen_saturation,
            heart_rate,
            systolic_bp,
            diastolic_bp,
            user,
        )
        if created:
            st.success(f"Created {len(created)} emergency alert(s).")
        else:
            st.info("No emergency thresholds were triggered.")
        st.rerun()


def render_alert_table(user: dict[str, str]) -> None:
    """Render visible alerts and resolution workflow."""
    alerts = visible_alerts(user)
    st.subheader("Emergency Alerts")
    if not alerts:
        st.info("No emergency alerts are available.")
        return

    alert_frame = pd.DataFrame(alerts)
    st.dataframe(alert_frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Export visible alerts",
        data=alert_frame.to_csv(index=False),
        file_name="emergency_alerts.csv",
        mime="text/csv",
        use_container_width=True,
    )
    if user.get("role") not in {"doctor", "admin"}:
        return

    active = [alert for alert in alerts if alert.get("status") == "Active"]
    if not active:
        st.success("No active alerts require resolution.")
        return

    selected = {alert_label(alert): alert for alert in active}[st.selectbox("Resolve active alert", [alert_label(alert) for alert in active])]
    with st.form("resolve_alert_form"):
        notes = st.text_area("Resolution Notes")
        submitted = st.form_submit_button("Resolve Alert", type="primary")
    if submitted:
        resolve_alert(str(selected["id"]), user, notes)
        st.success("Alert resolved.")
        st.rerun()


def main() -> None:
    """Render role-based emergency alert system."""
    configure_page("Emergency Alerts", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Emergency Alert System",
        "Detect critical patient conditions, notify care teams, and track emergency resolution.",
        "Alerts",
    )

    render_metrics(user)

    if user.get("role") in {"doctor", "admin"}:
        action_cols = st.columns(2)
        if action_cols[0].button("Scan Outcome Predictions"):
            created = generate_alerts_from_outcomes(user)
            st.success(f"Created {len(created)} alert(s) from outcome predictions.")
            st.rerun()
        if action_cols[1].button("Scan OCR Critical Findings"):
            created = generate_alerts_from_ocr(user)
            st.success(f"Created {len(created)} alert(s) from OCR findings.")
            st.rerun()

    render_vital_alert_form(user)
    render_alert_table(user)


main()
