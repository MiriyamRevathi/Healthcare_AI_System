"""Patient outcome prediction page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.auth import require_authenticated
from utils.outcome_engine import input_frame, predict_outcome, save_outcome_history, visible_outcome_history
from utils.ui import configure_page, render_sidebar_user


DISEASE_TYPES = ["Diabetes", "Heart Disease", "Kidney Disease", "Respiratory", "Other"]


def render_gauge(value: float, title: str, inverse: bool = False) -> None:
    """Render a percentage gauge."""
    steps = [
        {"range": [0, 30], "color": "#dcfce7" if not inverse else "#fee2e2"},
        {"range": [31, 70], "color": "#fef3c7"},
        {"range": [71, 100], "color": "#fee2e2" if not inverse else "#dcfce7"},
    ]
    st.plotly_chart(
        go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=value,
                title={"text": title},
                number={"suffix": "%"},
                gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#0f766e"}, "steps": steps},
            )
        ),
        use_container_width=True,
    )


def render_history(user: dict[str, str]) -> None:
    """Render role-aware outcome history."""
    history = visible_outcome_history(user)
    st.subheader("Outcome Prediction History")
    if not history:
        st.info("No outcome predictions have been saved yet.")
        return

    rows = [
        {
            "Date": item.get("created_at"),
            "Patient": item.get("created_by_name"),
            "Disease Type": item.get("inputs", {}).get("disease_type"),
            "Recovery Probability": item.get("result", {}).get("recovery_probability"),
            "ICU Requirement": item.get("result", {}).get("icu_requirement"),
            "ICU Probability": item.get("result", {}).get("icu_probability"),
            "Readmission Risk": item.get("result", {}).get("readmission_risk"),
            "Expected Stay": item.get("result", {}).get("expected_stay"),
        }
        for item in history
    ]
    frame = pd.DataFrame(rows)
    st.dataframe(frame, use_container_width=True, hide_index=True)

    if user.get("role") == "admin":
        st.subheader("Outcome Analytics")
        st.plotly_chart(
            px.histogram(frame, x="Disease Type", color="ICU Requirement", title="ICU Requirement by Disease Type"),
            use_container_width=True,
        )
        st.plotly_chart(
            px.scatter(
                frame,
                x="Recovery Probability",
                y="Readmission Risk",
                size="Expected Stay",
                color="Disease Type",
                title="Recovery vs Readmission Risk",
            ),
            use_container_width=True,
        )


def main() -> None:
    """Render outcome prediction form, visualizations, and history."""
    configure_page("Outcome Prediction", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Patient Outcome Prediction")
    st.caption("Predict recovery probability, ICU requirement, readmission risk, and expected hospital stay.")

    with st.form("outcome_prediction_form"):
        col1, col2, col3 = st.columns(3)
        age = col1.number_input("Age", min_value=0, max_value=125, value=45)
        gender = col2.selectbox("Gender", ["Female", "Male", "Other"])
        disease_type = col3.selectbox("Disease Type", DISEASE_TYPES)

        col4, col5, col6 = st.columns(3)
        blood_pressure = col4.number_input("Blood Pressure", min_value=50, max_value=260, value=125)
        glucose = col5.number_input("Glucose", min_value=40, max_value=400, value=110)
        cholesterol = col6.number_input("Cholesterol", min_value=80, max_value=500, value=190)

        col7, col8, col9 = st.columns(3)
        bmi = col7.number_input("BMI", min_value=10.0, max_value=70.0, value=25.0, step=0.1)
        previous_hospitalizations = col8.number_input("Previous Hospitalizations", min_value=0, max_value=20, value=0)
        severity_score = col9.slider("Severity Score", min_value=1, max_value=10, value=4)
        submitted = st.form_submit_button("Predict Patient Outcome", type="primary")

    if submitted:
        inputs = {
            "age": age,
            "gender": gender,
            "disease_type": disease_type,
            "blood_pressure": blood_pressure,
            "glucose": glucose,
            "cholesterol": cholesterol,
            "bmi": bmi,
            "previous_hospitalizations": previous_hospitalizations,
            "severity_score": severity_score,
        }
        result = predict_outcome(input_frame(**inputs))
        save_outcome_history(user, inputs, result)

        st.subheader("Predicted Outcomes")
        cols = st.columns(4)
        cols[0].metric("Recovery Probability", f"{result['recovery_probability']}%")
        cols[1].metric("ICU Requirement", str(result["icu_requirement"]))
        cols[2].metric("Readmission Risk", f"{result['readmission_risk']}%")
        cols[3].metric("Expected Stay", f"{result['expected_stay']} days")

        chart_frame = pd.DataFrame(
            [
                {"Metric": "Recovery Probability", "Value": result["recovery_probability"]},
                {"Metric": "ICU Probability", "Value": result["icu_probability"]},
                {"Metric": "Readmission Risk", "Value": result["readmission_risk"]},
            ]
        )
        st.plotly_chart(
            px.bar(chart_frame, x="Metric", y="Value", range_y=[0, 100], title="Outcome Probability Chart"),
            use_container_width=True,
        )

        gauge_cols = st.columns(2)
        with gauge_cols[0]:
            render_gauge(float(result["readmission_risk"]), "Readmission Risk Gauge")
        with gauge_cols[1]:
            render_gauge(float(result["recovery_probability"]), "Recovery Meter", inverse=True)

        if not result["model_available"]:
            st.warning("Using fallback scoring because outcome_model.pkl is not available.")
        st.success("Outcome prediction saved.")

    render_history(user)


main()
