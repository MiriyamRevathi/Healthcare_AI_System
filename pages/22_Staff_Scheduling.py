"""Staff scheduling optimization page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.staff_scheduler import (
    SHIFT_TYPES,
    STAFF_TYPES,
    add_department,
    add_staff,
    assign_shift,
    delete_staff,
    department_staffing_rows,
    get_staff_statistics,
    load_staff_store,
    predict_staff_requirements,
    remove_department,
    remove_shift,
    update_staff,
    visible_shifts,
)
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user, style_plotly_chart


def staff_label(staff: dict[str, object]) -> str:
    """Return readable staff label."""
    return f"{staff.get('full_name')} - {staff.get('staff_type')} - {staff.get('department')}"


def render_dashboard() -> None:
    """Render staffing metrics and Plotly charts."""
    stats = get_staff_statistics()
    forecast = predict_staff_requirements()

    metric_cards(
        [
            ("Total Staff", stats["total_staff"], "Roster size"),
            ("Active Staff", stats["active_staff"], "Available workforce"),
            ("Assigned Shifts", stats["assigned_shifts"], "Published coverage"),
            ("Today's Shifts", stats["todays_shifts"], "Current day load"),
        ]
    )

    st.subheader("AI Staffing Recommendations")
    metric_cards(
        [(staff_type, count, "Suggested count") for staff_type, count in forecast["suggested_staff_count"].items()],
        columns=4,
    )

    for alert in forecast["peak_hour_alerts"]:
        if alert.startswith("Staffing Gap Alert"):
            st.error(alert)
        else:
            st.warning(alert)

    chart_cols = st.columns(2)
    with chart_cols[0]:
        shift_rows = [{"Shift Type": key, "Count": value} for key, value in stats["shift_distribution"].items()]
        if shift_rows:
            st.plotly_chart(
                style_plotly_chart(px.pie(pd.DataFrame(shift_rows), names="Shift Type", values="Count", title="Shift Distribution")),
                use_container_width=True,
            )
        else:
            st.info("No shifts assigned yet.")

    with chart_cols[1]:
        department_rows = department_staffing_rows()
        if department_rows:
            st.plotly_chart(
                style_plotly_chart(px.bar(
                    pd.DataFrame(department_rows),
                    x="Department",
                    y="Count",
                    color="Staff Type",
                    barmode="group",
                    title="Department Staffing Levels",
                )),
                use_container_width=True,
            )
        else:
            st.info("No department staffing data yet.")

    st.subheader("Staffing Forecast Dashboard")
    forecast_frame = pd.DataFrame(forecast["forecast"])
    st.plotly_chart(
        style_plotly_chart(px.line(forecast_frame, x="date", y="suggested_staff_count", markers=True, title="Suggested Staff Count")),
        use_container_width=True,
    )


def render_admin_tools(user: dict[str, str]) -> None:
    """Render admin CRUD, shift assignment, and department management."""
    store = load_staff_store()
    staff_members = store["staff"]
    departments = store["departments"]

    st.subheader("Admin Scheduling Controls")
    tab_add, tab_edit, tab_shift, tab_departments = st.tabs(["Add Staff", "Edit/Delete Staff", "Assign Shifts", "Departments"])

    with tab_add:
        with st.form("add_staff_form"):
            full_name = st.text_input("Full Name")
            staff_type = st.selectbox("Staff Type", STAFF_TYPES)
            department = st.selectbox("Department", departments)
            qualification = st.text_input("Qualification")
            phone = st.text_input("Phone")
            email = st.text_input("Email")
            linked_user_id = st.text_input("Linked User ID", help="Optional: link this staff member to an auth user.")
            submitted = st.form_submit_button("Add Staff", type="primary")
        if submitted:
            add_staff(full_name, staff_type, department, qualification, phone, email, linked_user_id, user)
            st.success("Staff member added.")
            st.rerun()

    with tab_edit:
        if not staff_members:
            st.info("No staff members available.")
        else:
            options = {staff_label(item): item for item in staff_members}
            selected = options[st.selectbox("Select Staff", list(options))]
            with st.form("update_staff_form"):
                full_name = st.text_input("Full Name", value=str(selected.get("full_name") or ""))
                staff_type = st.selectbox("Staff Type", STAFF_TYPES, index=STAFF_TYPES.index(str(selected.get("staff_type") or "Doctors")))
                department = st.selectbox(
                    "Department",
                    departments,
                    index=departments.index(selected.get("department")) if selected.get("department") in departments else 0,
                )
                qualification = st.text_input("Qualification", value=str(selected.get("qualification") or ""))
                phone = st.text_input("Phone", value=str(selected.get("phone") or ""))
                email = st.text_input("Email", value=str(selected.get("email") or ""))
                linked_user_id = st.text_input("Linked User ID", value=str(selected.get("linked_user_id") or ""))
                status = st.selectbox("Status", ["Active", "Inactive"], index=0 if selected.get("status") == "Active" else 1)
                submitted = st.form_submit_button("Update Staff", type="primary")
            if submitted:
                update_staff(
                    str(selected["id"]),
                    full_name,
                    staff_type,
                    department,
                    qualification,
                    phone,
                    email,
                    linked_user_id,
                    status,
                    user,
                )
                st.success("Staff member updated.")
                st.rerun()
            confirm = st.checkbox("Confirm staff deletion")
            if st.button("Delete Staff", disabled=not confirm):
                delete_staff(str(selected["id"]), user)
                st.success("Staff member deleted.")
                st.rerun()

    with tab_shift:
        if not staff_members:
            st.info("Add staff before assigning shifts.")
        else:
            staff_options = {staff_label(item): item for item in staff_members}
            with st.form("assign_shift_form"):
                selected_staff = staff_options[st.selectbox("Staff Member", list(staff_options))]
                shift_date = st.date_input("Shift Date")
                shift_type = st.selectbox("Shift Type", SHIFT_TYPES)
                start_time = st.text_input("Start Time", value="09:00")
                end_time = st.text_input("End Time", value="17:00")
                department = st.selectbox("Shift Department", departments)
                notes = st.text_area("Notes")
                submitted = st.form_submit_button("Assign Shift", type="primary")
            if submitted:
                assign_shift(
                    str(selected_staff["id"]),
                    shift_date.isoformat(),
                    shift_type,
                    start_time,
                    end_time,
                    department,
                    notes,
                    user,
                )
                st.success("Shift assigned.")
                st.rerun()

            shifts = store["shifts"]
            if shifts:
                shift_options = {
                    f"{shift.get('staff_name')} - {shift.get('shift_date')} - {shift.get('shift_type')}": shift
                    for shift in shifts
                }
                selected_shift = shift_options[st.selectbox("Remove Shift", list(shift_options))]
                if st.button("Remove Selected Shift"):
                    remove_shift(str(selected_shift["id"]), user)
                    st.success("Shift removed.")
                    st.rerun()

    with tab_departments:
        st.write("Current Departments")
        st.dataframe(pd.DataFrame({"Department": departments}), use_container_width=True, hide_index=True)
        new_department = st.text_input("New Department")
        if st.button("Add Department"):
            add_department(new_department, user)
            st.success("Department added.")
            st.rerun()
        removable = [department for department in departments if department]
        if removable:
            selected_department = st.selectbox("Remove Department", removable)
            if st.button("Remove Selected Department"):
                remove_department(selected_department, user)
                st.success("Department removed.")
                st.rerun()


def render_schedule(user: dict[str, str]) -> None:
    """Render schedule view for doctors."""
    shifts = visible_shifts(user)
    st.subheader("Assigned Shifts")
    if not shifts:
        st.info("No shifts are assigned.")
        return
    frame = pd.DataFrame(shifts)
    st.dataframe(frame, use_container_width=True, hide_index=True)

    st.subheader("Team Schedule")
    team_frame = frame[["staff_name", "staff_type", "department", "shift_date", "shift_type", "start_time", "end_time"]]
    st.dataframe(team_frame, use_container_width=True, hide_index=True)


def main() -> None:
    """Render role-based staff scheduling."""
    configure_page("Staff Scheduling", allowed_roles={"doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "Staff Scheduling Optimization",
        "Manage staff, shifts, department coverage, workload signals, and AI staffing requirements.",
        "Staff",
    )

    if user.get("role") == "patient":
        st.error("Patients do not have access to staff scheduling.")
        st.stop()

    render_dashboard()

    if user.get("role") == "admin":
        render_admin_tools(user)
    elif user.get("role") == "doctor":
        render_schedule(user)


main()
