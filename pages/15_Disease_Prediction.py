"""AI disease prediction page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.auth import require_authenticated
from utils.prediction_engine import (
    input_frame,
    predict_all,
    save_prediction_history,
    visible_prediction_history,
)
from utils.ui import configure_page, page_header, render_sidebar_user, style_plotly_chart


def risk_color(risk: str) -> str:
    """Return a display color for a risk level."""
    return {"Low": "#2e7d32", "Medium": "#f59e0b", "High": "#c62828"}.get(risk, "#12343b")


def render_gauge(probability: float, title: str) -> None:
    """Render a probability gauge."""
    st.plotly_chart(
        go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=probability,
                title={"text": title},
                number={"suffix": "%"},
                gauge={
                    "axis": {"range": [0, 100]},
                    "bar": {"color": "#0f766e"},
                    "steps": [
                        {"range": [0, 30], "color": "#dcfce7"},
                        {"range": [31, 70], "color": "#fef3c7"},
                        {"range": [71, 100], "color": "#fee2e2"},
                    ],
                },
            )
        ),
        use_container_width=True,
    )


def render_history(user: dict[str, str]) -> None:
    """Render role-aware prediction history."""
    history = visible_prediction_history(user)
    st.subheader("Prediction History")
    if not history:
        st.info("No disease prediction history is available yet.")
        return

    rows = []
    for item in history:
        for result in item.get("results", []):
            rows.append(
                {
                    "Date": item.get("created_at"),
                    "Patient": item.get("created_by_name"),
                    "Disease": result.get("predicted_disease"),
                    "Probability": result.get("probability_score"),
                    "Risk Level": result.get("risk_level"),
                    "Model Available": result.get("model_available"),
                }
            )
    history_frame = pd.DataFrame(rows)
    st.dataframe(history_frame, use_container_width=True, hide_index=True)
    st.download_button(
        "Export prediction history",
        data=history_frame.to_csv(index=False),
        file_name="prediction_history.csv",
        mime="text/csv",
        use_container_width=True,
    )

    if user.get("role") == "admin" and rows:
        st.subheader("Prediction Analytics Dashboard")
        analytics_frame = pd.DataFrame(rows)
        risk_counts = analytics_frame.groupby(["Disease", "Risk Level"]).size().reset_index(name="Count")
        st.plotly_chart(style_plotly_chart(px.bar(risk_counts, x="Disease", y="Count", color="Risk Level", title="Risk Distribution by Disease")), use_container_width=True)


def main() -> None:
    """Render disease risk prediction workflow."""
    configure_page("AI Disease Prediction", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    page_header(
        "AI Disease Prediction",
        "Predict diabetes, heart disease, and kidney disease risk, then continue to outcome forecasting and treatment planning.",
        "Clinical AI",
    )
    link_cols = st.columns(4)
    with link_cols[0]:
        st.page_link("pages/17_Outcome_Prediction.py", label="Outcome prediction")
    with link_cols[1]:
        st.page_link("pages/18_Treatment_Recommendations.py", label="Treatment plans")
    with link_cols[2]:
        if user.get("role") in {"doctor", "admin"}:
            st.page_link("pages/16_Model_Performance.py", label="Model performance")
        else:
            st.page_link("pages/19_Medical_Report_Analysis.py", label="Medical report analysis")
    with link_cols[3]:
        st.page_link("pages/24_Reporting.py", label="Prediction reports")

    with st.form("disease_prediction_form"):
        col1, col2, col3 = st.columns(3)
        age = col1.number_input("Age", min_value=0, max_value=125, value=45)
        gender = col2.selectbox("Gender", ["Female", "Male", "Other"])
        bmi = col3.number_input("BMI", min_value=10.0, max_value=70.0, value=25.0, step=0.1)

        col4, col5, col6 = st.columns(3)
        blood_pressure = col4.number_input("Blood Pressure", min_value=50, max_value=260, value=120)
        glucose = col5.number_input("Glucose", min_value=40, max_value=400, value=100)
        cholesterol = col6.number_input("Cholesterol", min_value=80, max_value=500, value=190)

        col7, col8 = st.columns(2)
        smoking_status = col7.selectbox("Smoking Status", ["No", "Yes"])
        family_history = col8.selectbox("Family History", ["No", "Yes"])
        submitted = st.form_submit_button("Predict Disease Risk", type="primary")

    if submitted:
        inputs = {
            "age": age,
            "gender": gender,
            "bmi": bmi,
            "blood_pressure": blood_pressure,
            "glucose": glucose,
            "cholesterol": cholesterol,
            "smoking_status": smoking_status,
            "family_history": family_history,
        }
        row = input_frame(**inputs)
        results = predict_all(row)
        save_prediction_history(user, inputs, results)

        st.subheader("Prediction Results")
        cards = st.columns(3)
        for index, result in enumerate(results):
            with cards[index]:
                st.markdown(f"### {result['predicted_disease']}")
                st.metric("Probability Score", f"{result['probability_score']}%")
                st.markdown(
                    f"<strong style='color:{risk_color(str(result['risk_level']))}'>Risk Level: {result['risk_level']}</strong>",
                    unsafe_allow_html=True,
                )
                if not result["model_available"]:
                    st.caption("Using fallback scoring until the trained model file is available.")

        chart_frame = pd.DataFrame(results)
        st.plotly_chart(
            style_plotly_chart(px.bar(
                chart_frame,
                x="predicted_disease",
                y="probability_score",
                color="risk_level",
                range_y=[0, 100],
                title="Disease Risk Probability",
            )),
            use_container_width=True,
        )

        highest = max(results, key=lambda item: float(item["probability_score"]))
        render_gauge(float(highest["probability_score"]), f"Highest Risk: {highest['predicted_disease']}")
        st.success("Prediction saved to history.")

    render_history(user)


main()
