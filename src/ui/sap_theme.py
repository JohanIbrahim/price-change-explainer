"""inject_sap_theme(): adds assets/style.css to the page.

Colours, fonts and corner radii come from .streamlit/config.toml (Streamlit's own theming). The stylesheet only adds
what config.toml cannot express: the header and status bar, white cards, the tab underline, focus rings and small
screens. st.html() with a .css file sends only a <style> block (no scripts, no HTML), so unsafe_allow_html is not needed.
"""
from pathlib import Path

import streamlit as st

import settings

CSS = settings.ROOT / "assets" / "style.css"  # the project folder, or the unpacked folder of the installed program


def inject_sap_theme(css: Path = CSS) -> None:
    """Call once per run, right after st.set_page_config. A missing file only loses the extra styling."""
    if css.is_file():
        st.html(css)
