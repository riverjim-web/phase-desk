"""Where to find a Chrome for the tests. Set CHROME_PATH to override; with nothing found, Playwright's own Chromium is used."""
import os

CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def chrome_args():
    p = os.environ.get("CHROME_PATH")
    if p:
        return {"executable_path": p}
    for c in CANDIDATES:
        if os.path.exists(c):
            return {"executable_path": c}
    return {}
