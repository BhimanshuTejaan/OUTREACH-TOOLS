from pathlib import Path
import os
import sys

# Development imports use the canonical core; frozen builds bundle these modules.
if not getattr(sys, "frozen", False):
    _master = Path(__file__).resolve().parents[3]
    for _module_dir in ("transcriber", "instagram-scraper"):
        sys.path.insert(0, str(_master / "core" / _module_dir))

VERSION = "0.1.0-rc1"
SITE = "https://outreach-tools-blue.vercel.app"
RESOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "resources"
DATA = Path(os.environ.get("OUTREACH_TEST_DATA", str(Path(os.environ["LOCALAPPDATA"]) / "OutreachMachine")))
MODEL = DATA / "models" / "ggml-small.en.bin"
for folder in (DATA, DATA / "models", DATA / "logs", DATA / "tmp", DATA / "outbox"):
    folder.mkdir(parents=True, exist_ok=True)

def configure_browser():
    browser = next(iter((RESOURCES / "browser").glob("chromium-*/chrome-win*/chrome.exe")), None)
    if browser is None:
        raise RuntimeError("The included browser is missing. Please reinstall Outreach Machine.")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(RESOURCES / "browser")
    os.environ["OUTREACH_BROWSER_PATH"] = str(browser)
    os.environ["OUTREACH_DATA_DIR"] = str(DATA)
    return browser
