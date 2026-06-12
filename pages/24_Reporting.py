"""Downloadable reporting page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.report_generator import (
    available_reports_for_role,
    generate_csv_report,
    generate_pdf_report,
    report_dataframe,
    summary_statistics,
)
from utils.ui import configure_page, render_sidebar_user


def render_preview(report_type: str, user: dict[str, str]) -> None:
    """Render report KPIs, chart preview, and table."""
    frame = report_dataframe(report_type, user)
    summary = pd.DataFrame(summary_statistics(report_type, user))

    st.subheader("Report KPIs")
    cols = st.columns(4)
    for index, row in enumerate(summary.head(8).to_dict("records")):
        cols[index % 4].metric(str(row["KPI"]), str(row["Value"]))

    st.subheader("Report Preview")
    st.dataframe(frame, use_container_width=True, hide_index=True)

    numeric_columns = frame.select_dtypes(include="number").columns.tolist()
    text_columns = [column for column in frame.columns if column not in numeric_columns]
    if numeric_columns and text_columns and "Message" not in frame.columns:
        st.subheader("Chart Preview")
        st.plotly_chart(
            px.bar(frame, x=text_columns[0], y=numeric_columns[0], title=f"{report_type} Chart"),
            use_container_width=True,
        )


def main() -> None:
    """Render role-aware report generation."""
    configure_page("Reporting", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Reporting Module")
    st.caption("Generate downloadable PDF and CSV reports across healthcare system modules.")

    available_reports = available_reports_for_role(user.get("role", ""))
    if not available_reports:
        st.error("No reports are available for your role.")
        st.stop()

    report_type = st.selectbox("Select Report", available_reports)
    render_preview(report_type, user)

    st.subheader("Downloads")
    col_pdf, col_csv = st.columns(2)
    with col_pdf:
        if st.button("Generate PDF", type="primary"):
            path, data = generate_pdf_report(report_type, user)
            st.session_state["generated_pdf"] = {"path": str(path), "data": data, "name": path.name}
            st.success(f"PDF generated: {path.name}")
        if "generated_pdf" in st.session_state:
            st.download_button(
                "Download PDF",
                data=st.session_state["generated_pdf"]["data"],
                file_name=st.session_state["generated_pdf"]["name"],
                mime="application/pdf",
            )

    with col_csv:
        if st.button("Generate CSV", type="secondary"):
            path, data = generate_csv_report(report_type, user)
            st.session_state["generated_csv"] = {"path": str(path), "data": data, "name": path.name}
            st.success(f"CSV generated: {path.name}")
        if "generated_csv" in st.session_state:
            st.download_button(
                "Download CSV",
                data=st.session_state["generated_csv"]["data"],
                file_name=st.session_state["generated_csv"]["name"],
                mime="text/csv",
            )


main()
