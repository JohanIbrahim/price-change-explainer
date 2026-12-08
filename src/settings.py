"""STEP 0: settings.py - one settings loader for developers and for the installed program.

Order (SUBMISSION.md 3.3 rule 6): environment variables first (a developer's .env), then
%APPDATA%\\PriceChangeExplainer\\settings.json (written by the first-run pop-up). Names are the same as .env.example.
"""
import json
import os
import sys
from pathlib import Path

APP_NAME = "PriceChangeExplainer"
VERSION = "1.0.0"  # keep equal to AppVersion in installer/pcx.iss
# Installed (PyInstaller): the page, prompts and sample are unpacked next to the program in sys._MEIPASS
FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys._MEIPASS) / "src" if FROZEN else Path(__file__).resolve().parent
ROOT = HERE.parent
SAMPLE_DIR = ROOT / "sample_data"

NAMES = ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "LLM_TIMEOUT", "LLM_MAX_CALLS_PER_DAY",
         "EXPORTS_DIR", "COMPANY_DIR", "USE_SAMPLE_DATA", "LOG_DIR")
DEFAULTS = {"LLM_MODEL": "gpt-6-luna", "LLM_BASE_URL": "https://api.openai.com/v1", "LLM_TIMEOUT": "30",
            "LLM_MAX_CALLS_PER_DAY": "200", "USE_SAMPLE_DATA": "0"}


def data_home() -> Path:
    """The user's own data folder, outside the install folder."""
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / APP_NAME


def settings_file() -> Path:
    return data_home() / "settings.json"


def _load_dotenv() -> None:
    """Read a developer's .env without overriding what the shell already set (no extra dependency)."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and not line.lstrip().startswith("#") and name.strip() not in os.environ:
            os.environ[name.strip()] = value.strip().strip('"')


def load() -> dict:
    _load_dotenv()
    saved = {}
    if settings_file().exists():
        try:
            saved = json.loads(settings_file().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved = {}  # a damaged file means: run the first-run pop-up again
    values = {name: os.environ.get(name) or saved.get(name) or DEFAULTS.get(name, "") for name in NAMES}
    values["LOG_DIR"] = values["LOG_DIR"] or str(ROOT / "logs" if (ROOT / ".git").exists() else data_home() / "logs")
    return values


def save(values: dict) -> Path:
    """Only the first-run pop-up calls this. The file stays in the user's profile, never in the repo or installer."""
    data_home().mkdir(parents=True, exist_ok=True)
    clean = {name: str(values.get(name, "")) for name in NAMES if values.get(name) not in (None, "")}
    settings_file().write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return settings_file()


def is_configured(values: dict | None = None) -> bool:
    values = values or load()
    has_data = values["USE_SAMPLE_DATA"] == "1" or (values["EXPORTS_DIR"] and values["COMPANY_DIR"])
    return bool(values["LLM_API_KEY"] and has_data)


def data_folders(values: dict | None = None) -> tuple[Path, Path]:
    """(SAP exports folder, company Excel folder). The sample has the same layout as the real folders."""
    values = values or load()
    if values["USE_SAMPLE_DATA"] == "1":
        return SAMPLE_DIR / "exports", SAMPLE_DIR / "company_files"
    # A relative path in .env means "relative to the project folder", wherever the program is started from
    return ROOT / values["EXPORTS_DIR"], ROOT / values["COMPANY_DIR"]


def masked(key: str) -> str:
    """The browser and the logs only ever see the last four characters."""
    return "****" + key[-4:] if key else "(not set)"
