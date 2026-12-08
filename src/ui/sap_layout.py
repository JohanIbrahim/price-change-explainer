"""App shell in the SAP Fiori style: a header bar and a status bar, built from normal Streamlit elements.

The keys (sap_header, sap_status) give the containers the CSS classes .st-key-sap_header and .st-key-sap_status,
which assets/style.css styles. Nothing here reads data or touches session state.
"""
import streamlit as st


def header(app_name: str, environment: str, user: str = "Procurement") -> None:
    """App name and an environment tag on the left, a user placeholder on the right (the app has no sign-in)."""
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center",
                      key="sap_header"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small", width="content"):
            st.markdown(f":material/receipt_long: **{app_name}**")
            st.badge(environment, color="blue")
        st.markdown(f":gray[:material/account_circle: {user}]", width="content")


def status_bar(items: list[str]) -> None:
    """One line of short facts at the bottom of the page (version, data, AI, timing)."""
    with st.container(horizontal=True, gap="medium", key="sap_status"):
        for text in items:
            st.caption(text, width="content")
