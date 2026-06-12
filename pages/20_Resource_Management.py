"""Hospital resource management page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.resource_manager import (
    add_resource,
    allocate_resource,
    alert_status,
    available_quantity,
    delete_resource,
    demand_trends,
    load_resource_store,
    reject_request,
    release_resource,
    request_resource,
    resource_metrics,
    resource_summary,
    update_resource,
    utilization_percent,
    visible_allocations,
)
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def resource_label(resource: dict[str, object]) -> str:
    """Return a readable resource select label."""
    return f"{resource.get('name')} ({available_quantity(resource)} available)"


def render_dashboard() -> None:
    """Render utilization dashboard and charts."""
    metrics = resource_metrics()
    metric_cards(
        [
            ("Resource Utilization", f"{metrics['utilization_percent']}%", "Current allocation rate"),
            ("Available Resources", metrics["available_resources"], "Ready inventory"),
            ("Allocated Resources", metrics["allocated_resources"], "In active use"),
            ("Low Stock Resources", metrics["low_stock_resources"], "Needs review"),
        ]
    )

    resources = resource_summary()
    if not resources:
        st.info("No resources have been configured.")
        return

    frame = pd.DataFrame(resources)
    st.subheader("Availability")
    st.dataframe(
        frame[["name", "total", "allocated", "available", "utilization_percent", "alert"]],
        use_container_width=True,
        hide_index=True,
    )

    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(
            style_plotly_chart(px.pie(frame, names="name", values="allocated", title="Allocated Resources")),
            use_container_width=True,
        )
    with chart_cols[1]:
        st.plotly_chart(
            style_plotly_chart(px.bar(frame, x="name", y=["available", "allocated"], title="Available vs Allocated Resources")),
            use_container_width=True,
        )

    trends = demand_trends()
    if trends:
        st.subheader("Resource Demand Trends")
        st.plotly_chart(
            style_plotly_chart(px.bar(pd.DataFrame(trends), x="Resource", y="Demand", title="Resource Demand Trends")),
            use_container_width=True,
        )

    alerts = [item for item in resources if item.get("alert") != "Normal"]
    if alerts:
        st.subheader("Alerts")
        for resource in alerts:
            if resource.get("alert") == "Critical Resource Warning":
                st.error(f"{resource['name']}: {resource['alert']} ({resource['available']} available)")
            else:
                st.warning(f"{resource['name']}: {resource['alert']} ({resource['available']} available)")


def render_admin_tools(user: dict[str, str]) -> None:
    """Render admin CRUD, allocation, and release workflows."""
    store = load_resource_store()
    resources = store["resources"]

    st.subheader("Admin Resource Controls")
    tab_add, tab_update, tab_allocate, tab_release, tab_requests = st.tabs(
        ["Add", "Update/Delete", "Allocate", "Release", "Requests"]
    )

    with tab_add:
        with st.form("add_resource_form"):
            name = st.text_input("Resource Name")
            total = st.number_input("Total Quantity", min_value=0, value=0)
            unit = st.text_input("Unit", value="units")
            low_stock_threshold = st.number_input("Low Stock Threshold", min_value=0, value=5)
            critical_threshold = st.number_input("Critical Threshold", min_value=0, value=2)
            submitted = st.form_submit_button("Add Resource", type="primary")
        if submitted:
            add_resource(name, total, unit, low_stock_threshold, critical_threshold, user)
            st.success("Resource added.")
            st.rerun()

    with tab_update:
        if not resources:
            st.info("No resources available to update.")
        else:
            options = {resource_label(resource): resource for resource in resources}
            selected = options[st.selectbox("Select Resource", list(options), key="update_resource")]
            with st.form("update_resource_form"):
                total = st.number_input("Total Quantity", min_value=0, value=int(selected.get("total", 0) or 0))
                unit = st.text_input("Unit", value=str(selected.get("unit") or "units"))
                low_stock_threshold = st.number_input(
                    "Low Stock Threshold",
                    min_value=0,
                    value=int(selected.get("low_stock_threshold", 0) or 0),
                )
                critical_threshold = st.number_input(
                    "Critical Threshold",
                    min_value=0,
                    value=int(selected.get("critical_threshold", 0) or 0),
                )
                update_submitted = st.form_submit_button("Update Resource", type="primary")
            if update_submitted:
                update_resource(str(selected["id"]), total, unit, low_stock_threshold, critical_threshold, user)
                st.success("Resource updated.")
                st.rerun()

            confirm = st.checkbox("Confirm resource deletion")
            if st.button("Delete Resource", disabled=not confirm):
                delete_resource(str(selected["id"]), user)
                st.success("Resource deleted.")
                st.rerun()

    with tab_allocate:
        if not resources:
            st.info("No resources available to allocate.")
        else:
            options = {resource_label(resource): resource for resource in resources}
            selected = options[st.selectbox("Resource", list(options), key="allocate_resource")]
            quantity = st.number_input("Quantity", min_value=1, value=1)
            allocated_to_id = st.text_input("Allocate To User ID")
            allocated_to_name = st.text_input("Allocate To Name")
            if st.button("Allocate Resource", type="primary"):
                allocate_resource(str(selected["id"]), quantity, allocated_to_id, allocated_to_name, user)
                st.success("Resource allocated.")
                st.rerun()

    with tab_release:
        active_allocations = [item for item in store["allocations"] if item.get("status") == "Allocated"]
        if not active_allocations:
            st.info("No active allocations.")
        else:
            allocation_options = {
                f"{item.get('allocated_to_name')} - {item.get('resource_id')} - {item.get('quantity')}": item
                for item in active_allocations
            }
            selected_allocation = allocation_options[st.selectbox("Select Allocation", list(allocation_options))]
            if st.button("Release Resource", type="primary"):
                release_resource(str(selected_allocation["id"]), user)
                st.success("Resource released.")
                st.rerun()

    with tab_requests:
        pending_requests = [item for item in store["requests"] if item.get("status") == "Pending"]
        if not pending_requests:
            st.info("No pending resource requests.")
        else:
            request_options = {
                f"{item.get('requested_by_name')} - {item.get('resource_id')} - {item.get('quantity')}": item
                for item in pending_requests
            }
            selected_request = request_options[st.selectbox("Select Request", list(request_options))]
            st.write(selected_request.get("reason", ""))
            approve_col, reject_col = st.columns(2)
            if approve_col.button("Approve and Allocate", type="primary"):
                allocate_resource(
                    str(selected_request["resource_id"]),
                    int(selected_request["quantity"]),
                    str(selected_request["requested_by"]),
                    str(selected_request["requested_by_name"]),
                    user,
                    request_id=str(selected_request["id"]),
                )
                st.success("Request approved and allocated.")
                st.rerun()
            if reject_col.button("Reject Request"):
                reject_request(str(selected_request["id"]), user)
                st.success("Request rejected.")
                st.rerun()


def render_doctor_tools(user: dict[str, str]) -> None:
    """Render doctor request and availability tools."""
    resources = load_resource_store()["resources"]
    st.subheader("Request Resource")
    if not resources:
        st.info("No resources are configured.")
        return

    options = {resource_label(resource): resource for resource in resources}
    with st.form("doctor_request_resource_form"):
        selected = options[st.selectbox("Resource", list(options))]
        quantity = st.number_input("Quantity", min_value=1, value=1)
        reason = st.text_area("Reason")
        submitted = st.form_submit_button("Submit Request", type="primary")
    if submitted:
        request_resource(str(selected["id"]), quantity, reason, user)
        st.success("Resource request submitted.")
        st.rerun()


def render_patient_allocations(user: dict[str, str]) -> None:
    """Render patient read-only allocation view."""
    allocations = visible_allocations(user)
    st.subheader("My Allocated Resources")
    if not allocations:
        st.info("No resources are currently allocated to you.")
        return
    st.dataframe(pd.DataFrame(allocations), use_container_width=True, hide_index=True)


def main() -> None:
    """Render role-based hospital resource management."""
    configure_page("Resource Management", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Hospital Resource Management",
        "Manage inventory, utilization, allocations, requests, release workflows, and demand trends.",
        "Resources",
    )

    render_dashboard()

    if user.get("role") == "admin":
        render_admin_tools(user)
    elif user.get("role") == "doctor":
        render_doctor_tools(user)
    elif user.get("role") == "patient":
        render_patient_allocations(user)


main()
