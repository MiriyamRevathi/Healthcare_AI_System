"""Treatment recommendation page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.auth import require_authenticated
from utils.treatment_engine import (
    DISCLAIMER,
    category_distribution,
    create_recommendation,
    disease_recommendation_analysis,
    find_related_outcome,
    highest_risk_result,
    update_doctor_guidance,
    visible_disease_predictions,
    visible_outcomes,
    visible_recommendations,
)
from utils.ui import configure_page, render_sidebar_user


def recommendation_label(record: dict[str, object]) -> str:
    """Return a readable select label."""
    return (
        f"{record.get('patient_name') or 'Patient'} - {record.get('disease')} "
        f"({record.get('risk_level')}) - {record.get('created_at')}"
    )


def prediction_label(record: dict[str, object]) -> str:
    """Return a readable prediction label."""
    result = highest_risk_result(record) or {}
    disease = result.get("predicted_disease", "Disease")
    risk = result.get("risk_level", "Risk")
    return f"{record.get('created_by_name') or 'Patient'} - {disease} ({risk}) - {record.get('created_at')}"


def render_recommendation(record: dict[str, object]) -> None:
    """Render one recommendation record."""
    st.markdown(f"### {record.get('disease')} Treatment Recommendations")
    st.caption(f"Patient: {record.get('patient_name') or 'Unknown'} | Risk: {record.get('risk_level')}")
    st.warning(str(record.get("disclaimer") or DISCLAIMER))

    recommendations = record.get("recommendations", {})
    if isinstance(recommendations, dict):
        for category, items in recommendations.items():
            st.markdown(f"#### {category}")
            if isinstance(items, list):
                for item in items:
                    st.write(f"- {item}")
            else:
                st.write(items)

    if record.get("symptoms"):
        st.subheader("Patient Symptoms")
        st.write(record["symptoms"])
    if record.get("doctor_notes"):
        st.subheader("Doctor Notes")
        st.write(record["doctor_notes"])
    if record.get("custom_treatment_plan"):
        st.subheader("Custom Treatment Plan")
        st.write(record["custom_treatment_plan"])


def render_analytics(records: list[dict[str, object]]) -> None:
    """Render recommendation analytics."""
    st.subheader("Recommendation Analytics")
    if not records:
        st.info("No recommendation analytics are available yet.")
        return

    category_rows = category_distribution(records)
    disease_rows = disease_recommendation_analysis(records)
    if category_rows:
        st.plotly_chart(
            px.pie(pd.DataFrame(category_rows), names="Category", values="Count", title="Treatment Category Distribution"),
            use_container_width=True,
        )
    if disease_rows:
        frame = pd.DataFrame(disease_rows)
        st.plotly_chart(
            px.bar(
                frame,
                x="Disease",
                y="Count",
                color="Category",
                barmode="group",
                title="Disease vs Recommendation Analysis",
            ),
            use_container_width=True,
        )


def main() -> None:
    """Render treatment recommendation workflow and role-specific views."""
    configure_page("Treatment Recommendations", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    st.title("Treatment Recommendation Engine")
    st.caption("Patient Symptoms -> Disease Prediction -> Outcome Prediction -> Treatment Recommendation")
    st.warning(DISCLAIMER)

    predictions = visible_disease_predictions(user)
    outcomes = visible_outcomes(user)
    recommendations = visible_recommendations(user)

    st.subheader("Generate Recommendation")
    if not predictions:
        st.info("Run Disease Prediction first. Outcome Prediction can further refine recommendations.")
    else:
        prediction_options = {prediction_label(item): item for item in predictions}
        selected_prediction = prediction_options[st.selectbox("Select disease prediction", list(prediction_options))]
        related_outcome = find_related_outcome(selected_prediction, outcomes)
        symptoms = st.text_area("Patient Symptoms", placeholder="Describe current symptoms, duration, and severity.")
        if related_outcome:
            st.success("A related outcome prediction was found and will be included.")
        else:
            st.info("No related outcome prediction found. Recommendation will use disease prediction only.")

        if st.button("Generate Treatment Recommendation", type="primary"):
            create_recommendation(selected_prediction, related_outcome, user, symptoms)
            st.success("Treatment recommendation generated and saved.")
            st.rerun()

    st.subheader("Saved Recommendations")
    if not recommendations:
        st.info("No saved recommendations are available yet.")
    else:
        options = {recommendation_label(item): item for item in recommendations}
        selected = options[st.selectbox("Open recommendation", list(options))]
        render_recommendation(selected)

        if user.get("role") in {"doctor", "admin"}:
            st.subheader("Doctor Guidance")
            with st.form("doctor_guidance_form"):
                doctor_notes = st.text_area("Doctor Notes", value=str(selected.get("doctor_notes") or ""))
                custom_treatment_plan = st.text_area(
                    "Custom Treatment Plan",
                    value=str(selected.get("custom_treatment_plan") or ""),
                )
                submitted = st.form_submit_button("Save Doctor Guidance", type="primary")
            if submitted:
                update_doctor_guidance(str(selected["id"]), doctor_notes, custom_treatment_plan, user)
                st.success("Doctor guidance saved.")
                st.rerun()

    if user.get("role") == "admin":
        render_analytics(recommendations)


main()
