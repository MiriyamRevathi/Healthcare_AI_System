"""Medical report OCR analysis page."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.ocr_engine import (
    SUPPORTED_REPORT_TYPES,
    abnormal_value_rows,
    analyze_medical_report,
    extract_text,
    risk_distribution,
    save_analysis_record,
    save_uploaded_report,
    update_doctor_observations,
    visible_report_analyses,
)
from utils.ui import configure_page, render_sidebar_user


def render_analysis(record: dict[str, object]) -> None:
    """Render a saved report analysis."""
    analysis = record.get("analysis", {})
    st.markdown(f"### {record.get('report_type')} Analysis")
    st.caption(f"Uploaded by {record.get('uploaded_by_name')} on {record.get('created_at')}")
    st.metric("Overall Status", analysis.get("overall_status", "Unknown"))

    findings = analysis.get("findings", [])
    if findings:
        st.subheader("Extracted Values")
        st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)

        chart_rows = [item for item in findings if item.get("value") is not None]
        if chart_rows:
            st.plotly_chart(
                px.bar(
                    pd.DataFrame(chart_rows),
                    x="metric",
                    y="value",
                    color="status",
                    title="Health Metrics Chart",
                ),
                use_container_width=True,
            )

    alerts = analysis.get("risk_alerts", [])
    st.subheader("Risk Alerts")
    if alerts:
        for alert in alerts:
            st.error(alert)
    else:
        st.success("No risk alerts detected.")

    extracted_text = str(record.get("extracted_text") or "")
    with st.expander("Extracted Text"):
        st.text_area("OCR Output", value=extracted_text, height=220, disabled=True)
        st.download_button(
            "Download Extracted Text Report",
            data=extracted_text,
            file_name=f"extracted_report_{record.get('id')}.txt",
            mime="text/plain",
        )

    if record.get("doctor_observations"):
        st.subheader("Doctor Observations")
        st.write(record["doctor_observations"])


def render_analytics(records: list[dict[str, object]]) -> None:
    """Render admin report analytics."""
    st.subheader("Report Analytics")
    if not records:
        st.info("No report analysis records are available.")
        return

    distribution = risk_distribution(records)
    if distribution:
        st.plotly_chart(
            px.pie(pd.DataFrame(distribution), names="Status", values="Count", title="Risk Distribution Chart"),
            use_container_width=True,
        )

    abnormal_rows = abnormal_value_rows(records)
    st.subheader("Abnormal Value Dashboard")
    if abnormal_rows:
        abnormal_frame = pd.DataFrame(abnormal_rows)
        st.dataframe(abnormal_frame, use_container_width=True, hide_index=True)
        st.plotly_chart(
            px.bar(
                abnormal_frame,
                x="Metric",
                y="Value",
                color="Status",
                facet_col="Report Type",
                title="Abnormal Values by Report Type",
            ),
            use_container_width=True,
        )
    else:
        st.success("No abnormal values found in stored analyses.")


def main() -> None:
    """Render upload, OCR analysis, review, and analytics workflows."""
    configure_page("Medical Report Analysis", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Medical Report Analysis")
    st.caption("Upload PDF, PNG, JPG, or JPEG medical reports for OCR-based value extraction and risk alerts.")

    if user.get("role") in {"patient", "doctor", "admin"}:
        st.subheader("Upload Report")
        report_type = st.selectbox("Report Type", SUPPORTED_REPORT_TYPES)
        uploaded_file = st.file_uploader("Upload report", type=["pdf", "png", "jpg", "jpeg"])
        if uploaded_file and st.button("Analyze Report", type="primary"):
            try:
                file_info = save_uploaded_report(uploaded_file)
                extracted_text = extract_text(Path(file_info["path"]))
                analysis = analyze_medical_report(extracted_text, report_type)
                save_analysis_record(user, report_type, file_info, extracted_text, analysis)
                st.success("Report analyzed and saved.")
                st.rerun()
            except RuntimeError as exc:
                st.error(str(exc))
            except ValueError as exc:
                st.error(str(exc))

    records = visible_report_analyses(user)
    st.subheader("Report Review")
    if not records:
        st.info("No report analyses are available yet.")
    else:
        options = {
            f"{record.get('uploaded_by_name')} - {record.get('report_type')} - {record.get('created_at')}": record
            for record in records
        }
        selected = options[st.selectbox("Select report analysis", list(options))]
        render_analysis(selected)

        if user.get("role") in {"doctor", "admin"}:
            st.subheader("Doctor Observations")
            with st.form("doctor_observations_form"):
                observations = st.text_area(
                    "Observations",
                    value=str(selected.get("doctor_observations") or ""),
                    height=140,
                )
                submitted = st.form_submit_button("Save Observations", type="primary")
            if submitted:
                update_doctor_observations(str(selected["id"]), observations, user)
                st.success("Observations saved.")
                st.rerun()

    if user.get("role") == "admin":
        render_analytics(records)


main()
