"""AI chatbot assistant page."""

from __future__ import annotations

import streamlit as st

from utils.auth import require_authenticated
from utils.chatbot_engine import SUGGESTED_QUESTIONS, load_chat_history
from utils.ui import configure_page, metric_cards, page_header, render_sidebar_user


def main() -> None:
    """Render the assistant hub while the chatbot lives in the floating widget."""
    configure_page("AI Chatbot Assistant", allowed_roles={"patient", "doctor", "admin"})
    user = require_authenticated()
    render_sidebar_user(user)

    history = load_chat_history(user)
    page_header(
        "Care Assistant",
        "Use the floating assistant in the bottom-right corner for role-aware guidance, prediction explanations, reports, appointments, resources, and system navigation.",
        "Floating Chatbot",
    )

    metric_cards(
        [
            ("Chat Turns", len(history), "Saved for your account"),
            ("Role Context", user.get("role", "User").title(), "Responses adapt to access"),
            ("Suggested Prompts", len(SUGGESTED_QUESTIONS), "Available in the widget"),
        ],
        columns=3,
    )

    st.info("Click the Care Assistant button in the bottom-right corner to open, minimize, maximize, or continue your chat.")

    st.subheader("Recent Conversation")
    if not history:
        st.write("No saved messages yet. Open the floating assistant to start a new conversation.")
        return

    for item in history[-5:]:
        with st.chat_message("user"):
            st.write(item.get("message", ""))
        with st.chat_message("assistant"):
            st.write(item.get("response", ""))
            st.caption(f"Mode: {item.get('mode', 'Rule-Based Mode')}")


main()
