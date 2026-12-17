"""Runtime theme loader using Streamlit session_state and theme/palette.py."""

from __future__ import annotations

import streamlit as st

from theme.calm import TEXT_SCALES, build_calm_css
from theme.css import build_css
from theme.palette import get_palette


def ensure_theme_state() -> str:
    """Initialize and return the active theme name ('light' or 'dark')."""
    val = st.session_state.get("theme") if hasattr(st.session_state, "get") else None
    if val not in ("light", "dark"):
        st.session_state["theme"] = "light"
        return "light"
    return str(val)


def toggle_theme() -> str:
    """Toggle between 'light' and 'dark' theme in session_state."""
    current = ensure_theme_state()
    nxt = "dark" if current == "light" else "light"
    st.session_state["theme"] = nxt
    return nxt


def get_active_palette() -> dict[str, str]:
    """Return the active theme's palette dictionary."""
    return get_palette(ensure_theme_state())


def inject_current_theme() -> dict[str, str]:
    """Inject CSS for the active session_state theme and return its palette."""
    palette = get_active_palette()
    st.markdown(build_css(palette), unsafe_allow_html=True)
    scale = TEXT_SCALES.get(st.session_state.get("text_scale_label", "100%"), 1.0)
    st.markdown(
        build_calm_css(scale, bool(st.session_state.get("high_contrast", False))),
        unsafe_allow_html=True,
    )
    return palette
