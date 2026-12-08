"""Draw docs/architecture.png from docs/architecture.html (developer tool, needs Google Chrome or Microsoft Edge).

Usage: python scripts/render_diagram.py [height in pixels, default 615]
"""
import shutil
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            shutil.which("chrome") or "", shutil.which("msedge") or ""]


def main() -> None:
    browser = next((b for b in BROWSERS if b and Path(b).exists()), None)
    if not browser:
        sys.exit("Chrome or Edge not found.")
    height = sys.argv[1] if len(sys.argv) > 1 else "615"
    subprocess.run([browser, "--headless=new", "--hide-scrollbars", "--force-device-scale-factor=1.5",
                    f"--window-size=1400,{height}", f"--screenshot={DOCS / 'architecture.png'}",
                    (DOCS / "architecture.html").as_uri()], check=True, timeout=60)
    print("docs/architecture.png written")


if __name__ == "__main__":
    main()
