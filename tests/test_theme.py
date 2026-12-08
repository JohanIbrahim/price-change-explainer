"""The SAP Fiori-like look: the theme files are valid and the page still runs with them (sample data, no AI call)."""
import re
import tomllib

from streamlit.testing.v1 import AppTest

import settings
from ui import sap_theme

CSS = sap_theme.CSS.read_text(encoding="utf-8")


def test_stylesheet_has_no_less_than_sign():
    # Streamlit's HTML cleaner drops the whole <style> block if the CSS contains "<", even inside a comment
    assert "<" not in CSS


def test_stylesheet_uses_variables_and_few_important():
    for name in ("--sap-primary", "--sap-bg", "--sap-surface", "--sap-border", "--sap-text", "--sap-text-muted",
                 "--sap-success", "--sap-warning", "--sap-error", "--sap-info"):
        assert f"{name}:" in CSS, name
    # !important only inside the reduced-motion block (4 lines), nowhere else
    code = re.sub(r"/\*.*?\*/", "", CSS, flags=re.DOTALL)  # without comments
    assert code.count("!important") == 4
    assert code.index("!important") > code.index("prefers-reduced-motion")


def test_config_theme_colours():
    theme = tomllib.loads((settings.ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    assert theme["primaryColor"] == "#0a6ed1"
    assert theme["backgroundColor"] == "#f7f7f7"
    assert theme["textColor"] == "#32363a"
    assert (theme["greenColor"], theme["orangeColor"], theme["redColor"]) == ("#107e3e", "#e76500", "#bb0000")
    assert "googleapis" not in theme["font"]  # no web fonts: the installed program works offline


def test_page_runs_with_theme(monkeypatch):
    monkeypatch.setenv("USE_SAMPLE_DATA", "1")
    monkeypatch.setenv("LLM_API_KEY", "placeholder-not-a-real-key")  # the page needs a key set; no AI call is made
    at = AppTest.from_file(str(settings.HERE / "app.py"), default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value.startswith("2000")
    labels = [t.label.split(": ", 1)[1] for t in at.tabs]  # without the icon
    assert labels == ["Answer", "Items and suppliers", "2027 outlook", "Data quality"]
    assert any("Sample data" in m.value for m in at.markdown)  # environment tag in the header bar
    assert "--sap-primary" in str(at._tree[2].children[0].proto)  # the stylesheet was sent (as an event, no space)
