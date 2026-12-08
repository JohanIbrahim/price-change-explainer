"""build.py - build the installed program with PyInstaller (SUBMISSION.md 3.5). Run on Windows:

    .venv\Scripts\python.exe installer\build.py

Output: installer\dist\PriceChangeExplainer\PriceChangeExplainer.exe (a folder with Python and every library inside).
Then installer\pcx.iss (Inno Setup) packs that folder into one Setup .exe.
The bundle holds the page's code, the prompts and the small sample - never .env, a key, logs or the real legacy data
(checked at the end; the build fails if anything like that is found).
"""
import re
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "installer" / "dist"
SEP = ";" if sys.platform == "win32" else ":"


def data(source: str, target: str) -> list[str]:
    return ["--add-data", f"{ROOT / source}{SEP}{target}"]


def main() -> None:
    args = [str(ROOT / "src" / "launcher.py"), "--name", "PriceChangeExplainer", "--onedir", "--windowed", "--noconfirm",
            "--distpath", str(DIST), "--workpath", str(ROOT / "installer" / "build"), "--specpath", str(ROOT / "installer" / "build"),
            "--paths", str(ROOT / "src"),
            # Streamlit needs its web files and its version information inside the bundle
            "--collect-all", "streamlit", "--copy-metadata", "streamlit", "--hidden-import", "openpyxl", "--hidden-import", "httpx"]
    for py in sorted((ROOT / "src").glob("*.py")):
        args += data(f"src/{py.name}", "src")  # the page runs from source files, like in development
    args += data("src/ui", "src/ui")  # header, status bar and theme loader of the page
    args += data("prompts", "prompts") + data(".streamlit", ".streamlit") + data("assets", "assets")  # theme + CSS
    args += data("sample_data/exports", "sample_data/exports") + data("sample_data/company_files", "sample_data/company_files")
    PyInstaller.__main__.run(args)
    # Streamlit ships notes for coding assistants; the page does not need them and their long paths break Inno Setup
    shutil.rmtree(DIST / "PriceChangeExplainer" / "_internal" / "streamlit" / ".agents", ignore_errors=True)
    check(DIST / "PriceChangeExplainer")


def check(folder: Path) -> None:
    """Fail the build if a secret or the real data got in."""
    problems = []
    for f in folder.rglob("*"):
        if not f.is_file():
            continue
        name = f.relative_to(folder).as_posix()
        if f.name == ".env" or f.suffix in (".sqlite", ".db", ".jsonl"):
            problems.append(f"{name}: must not be in the installer")
        if f.suffix in (".py", ".md", ".json", ".toml", ".txt", ".csv") and re.search(rb"sk-[A-Za-z0-9_-]{20,}", f.read_bytes()):
            problems.append(f"{name}: looks like an API key")
    for needed in ("_internal/assets/style.css", "_internal/src/ui/sap_theme.py", "_internal/.streamlit/config.toml"):
        if not (folder / needed).is_file():
            problems.append(f"{needed}: missing, the page would lose its look")
    products = {p.name.split("_")[2] for p in (folder / "_internal" / "sample_data" / "company_files" / "Old Product Bom").glob("*.xlsx")}
    if len(products) > 3:
        problems.append(f"more than the 3 sample products: {sorted(products)}")
    if problems:
        sys.exit("\n".join(problems))
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1e6
    print(f"built {folder} ({size:.0f} MB), sample products {sorted(products)}, no key or .env found")


if __name__ == "__main__":
    main()
