"""Hospital bed management page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.bed_manager import (
    BED_STATUSES,
    BED_TYPES,
    add_bed,
    allocate_bed,
    available_beds,
    delete_bed,
    get_bed_statistics,
    load_bed_store,
    occupancy_trends,
    predict_future_bed_demand,
    reject_request,
    release_bed,
    request_bed,
    transfer_bed,
    update_bed,
    visible_assignments,
)
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def bed_label(bed: dict[str, object]) -> str:
    """Return a readable bed label."""
    return f"{bed.get('bed_number')} - {bed.get('bed_type')} - {bed.get('status')}"


def render_dashboard() -> None:
    """Render occupancy dashboard, alerts, and visualizations."""
    stats = get_bed_statistics()
    metric_cards(
        [
            ("Bed Occupancy", f"{stats['occupancy_percent']}%", "Total capacity"),
            ("Available Beds", stats["available_beds"], "Open for assignment"),
            ("Occupied Beds", stats["occupied_beds"], "Currently assigned"),
            ("ICU Occupancy", f"{stats['icu_occupancy']}%", "Critical care load"),
            ("Emergency Occupancy", f"{stats['emergency_occupancy']}%", "Emergency capacity"),
        ],
        columns=5,
    )

    if float(stats["occupancy_percent"]) >= 100:
        st.error("Full Occupancy Alert")
    if float(stats["icu_occupancy"]) >= 85:
        st.warning("ICU Capacity Warning")
    if float(stats["emergency_occupancy"]) >= 85:
        st.warning("Emergency Capacity Warning")

    beds = load_bed_store()["beds"]
    if not beds:
        st.info("No beds have been configured yet.")
        return

    frame = pd.DataFrame(beds)
    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(
            style_plotly_chart(px.histogram(frame, x="bed_type", color="status", barmode="group", title="Bed Type Distribution")),
            use_container_width=True,
        )
    with chart_cols[1]:
        trends = pd.DataFrame(occupancy_trends())
        st.plotly_chart(
            style_plotly_chart(px.line(trends, x="date", y=["allocations", "releases", "net_demand"], title="Bed Utilization Trends")),
            use_container_width=True,
        )

    forecast = pd.DataFrame(predict_future_bed_demand())
    st.subheader("AI Bed Demand Forecast")
    st.caption(f"Forecasting method: {forecast['method'].iloc[0] if not forecast.empty else 'Moving Average'}")
    st.plotly_chart(
        style_plotly_chart(px.bar(forecast, x="date", y="predicted_demand", title="Predicted Future Bed Demand")),
        use_container_width=True,
    )


def render_admin_tools(user: dict[str, str]) -> None:
    """Render admin bed CRUD and allocation tools."""
    store = load_bed_store()
    beds = store["beds"]
    st.subheader("Admin Bed Controls")
    tab_add, tab_edit, tab_allocate, tab_release, tab_transfer, tab_requests = st.tabs(
        ["Add", "Edit/Delete", "Allocate", "Release", "Transfer", "Requests"]
    )

    with tab_add:
        with st.form("add_bed_form"):
            bed_number = st.text_input("Bed Number")
            bed_type = st.selectbox("Bed Type", BED_TYPES)
            ward = st.text_input("Ward")
            floor = st.text_input("Floor")
            submitted = st.form_submit_button("Add Bed", type="primary")
        if submitted:
            add_bed(bed_number, bed_type, ward, floor, user)
            st.success("Bed added.")
            st.rerun()

    with tab_edit:
        if not beds:
            st.info("No beds available.")
        else:
            options = {bed_label(bed): bed for bed in beds}
            selected = options[st.selectbox("Select Bed", list(options), key="edit_bed")]
            with st.form("edit_bed_form"):
                bed_number = st.text_input("Bed Number", value=str(selected.get("bed_number") or ""))
                bed_type = st.selectbox("Bed Type", BED_TYPES, index=BED_TYPES.index(str(selected.get("bed_type") or "General Beds")))
                ward = st.text_input("Ward", value=str(selected.get("ward") or ""))
                floor = st.text_input("Floor", value=str(selected.get("floor") or ""))
                status = st.selectbox("Status", BED_STATUSES, index=BED_STATUSES.index(str(selected.get("status") or "Available")))
                submitted = st.form_submit_button("Update Bed", type="primary")
            if submitted:
                update_bed(str(selected["id"]), bed_number, bed_type, ward, floor, status, user)
                st.success("Bed updated.")
                st.rerun()
            confirm = st.checkbox("Confirm bed deletion")
            if st.button("Delete Bed", disabled=not confirm):
                delete_bed(str(selected["id"]), user)
                st.success("Bed deleted.")
                st.rerun()

    with tab_allocate:
        available = available_beds()
        if not available:
            st.info("No available beds.")
        else:
            selected = {bed_label(bed): bed for bed in available}[st.selectbox("Available Bed", [bed_label(bed) for bed in available])]
            patient_id = st.text_input("Patient User ID")
            patient_name = st.text_input("Patient Name")
            if st.button("Allocate Bed", type="primary"):
                allocate_bed(str(selected["id"]), patient_id, patient_name, user)
                st.success("Bed allocated.")
                st.rerun()

    with tab_release:
        occupied = [bed for bed in beds if bed.get("status") == "Occupied"]
        if not occupied:
            st.info("No occupied beds.")
        else:
            selected = {bed_label(bed): bed for bed in occupied}[st.selectbox("Occupied Bed", [bed_label(bed) for bed in occupied])]
            if st.button("Release Bed", type="primary"):
                release_bed(str(selected["id"]), user)
                st.success("Bed released.")
                st.rerun()

    with tab_transfer:
        occupied = [bed for bed in beds if bed.get("status") == "Occupied"]
        available = available_beds()
        if not occupied or not available:
            st.info("Transfers require at least one occupied bed and one available bed.")
        else:
            current = {bed_label(bed): bed for bed in occupied}[st.selectbox("Current Bed", [bed_label(bed) for bed in occupied])]
            new = {bed_label(bed): bed for bed in available}[st.selectbox("New Bed", [bed_label(bed) for bed in available])]
            if st.button("Transfer Bed", type="primary"):
                transfer_bed(str(current["id"]), str(new["id"]), user)
                st.success("Patient transferred.")
                st.rerun()

    with tab_requests:
        pending = [request for request in store["requests"] if request.get("status") == "Pending"]
        if not pending:
            st.info("No pending bed requests.")
        else:
            request_options = {
                f"{item.get('patient_name')} - {item.get('bed_type')} - {item.get('requested_by_name')}": item
                for item in pending
            }
            selected_request = request_options[st.selectbox("Pending Request", list(request_options))]
            st.write(selected_request.get("reason", ""))
            matching_beds = available_beds(str(selected_request["bed_type"]))
            if matching_beds:
                selected_bed = {bed_label(bed): bed for bed in matching_beds}[
                    st.selectbox("Allocate Bed", [bed_label(bed) for bed in matching_beds])
                ]
                if st.button("Approve and Allocate", type="primary"):
                    allocate_bed(
                        str(selected_bed["id"]),
                        str(selected_request["patient_id"]),
                        str(selected_request["patient_name"]),
                        user,
                        request_id=str(selected_request["id"]),
                    )
                    st.success("Request approved and bed allocated.")
                    st.rerun()
            else:
                st.warning("No matching beds are available.")
            if st.button("Reject Request"):
                reject_request(str(selected_request["id"]), user)
                st.success("Request rejected.")
                st.rerun()


def render_doctor_tools(user: dict[str, str]) -> None:
    """Render doctor request and assignment view."""
    st.subheader("Request Bed Allocation")
    with st.form("doctor_bed_request_form"):
        bed_type = st.selectbox("Bed Type", BED_TYPES)
        patient_id = st.text_input("Patient User ID")
        patient_name = st.text_input("Patient Name")
        reason = st.text_area("Reason")
        submitted = st.form_submit_button("Submit Request", type="primary")
    if submitted:
        request_bed(bed_type, patient_id, patient_name, reason, user)
        st.success("Bed request submitted.")
        st.rerun()

    st.subheader("Patient Bed Assignments")
    assignments = visible_assignments(user)
    if assignments:
        st.dataframe(pd.DataFrame(assignments), use_container_width=True, hide_index=True)
    else:
        st.info("No patient bed assignments found.")


def render_patient_view(user: dict[str, str]) -> None:
    """Render patient assigned bed view."""
    st.subheader("My Assigned Bed")
    assignments = visible_assignments(user)
    if assignments:
        st.dataframe(pd.DataFrame(assignments), use_container_width=True, hide_index=True)
    else:
        st.info("No bed is currently assigned to you.")


def main() -> None:
    """Render role-based bed management."""
    configure_page("Bed Management", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Bed Management System",
        "Manage bed allocation, occupancy, transfers, patient requests, and AI demand forecasting.",
        "Beds",
    )

    render_dashboard()

    if user.get("role") == "admin":
        render_admin_tools(user)
    elif user.get("role") == "doctor":
        render_doctor_tools(user)
    elif user.get("role") == "patient":
        render_patient_view(user)


main()
