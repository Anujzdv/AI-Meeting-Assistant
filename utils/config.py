"""Configuration helpers shared by local runs and Streamlit Cloud."""

import os


def get_secret(name: str, default: str = "") -> str:
    """Read a setting from environment variables or Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value

    try:
        import streamlit as st

        value = st.secrets.get(name, default)
    except Exception:
        # Streamlit secrets are unavailable during CLI use or before setup.
        value = default
    return str(value or default)
