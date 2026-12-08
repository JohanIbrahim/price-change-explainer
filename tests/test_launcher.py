"""First-run checks that do not need a screen: folder description, free port, settings order."""
import json

import launcher
import settings


def test_folder_check(tmp_path):
    assert launcher.describe_folder(str(tmp_path / "missing"))[0] is False
    assert launcher.describe_folder(str(tmp_path)) == (False, "No CSV or Excel files in this folder. Is it the right one?")
    (tmp_path / "a.csv").write_text("x", encoding="utf-8")
    assert launcher.describe_folder(str(tmp_path)) == (True, "Found 1 .csv file(s).")


def test_free_port_is_number():
    assert 0 < launcher.free_port() < 65536


def test_environment_wins_over_settings_file(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(settings, "ROOT", tmp_path)  # no developer .env here
    settings.save({"LLM_MODEL": "from-file", "LLM_API_KEY": "file-key-1234"})
    saved = json.loads(settings.settings_file().read_text(encoding="utf-8"))
    assert str(tmp_path) in str(settings.settings_file())  # user's data folder, not the install folder
    assert saved["LLM_MODEL"] == "from-file"
    monkeypatch.setenv("LLM_MODEL", "from-env")
    assert settings.load()["LLM_MODEL"] == "from-env"
    assert settings.masked("file-key-1234") == "****1234"
