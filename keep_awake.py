"""Keep Streamlit Community Cloud apps awake, and check that each one shows its page.

Streamlit puts an app to sleep after about 12 hours without visitors. A plain
HTTP ping (curl) does not count as a visit, so this opens each app in a real
headless browser. If the app is asleep, it clicks the wake-up button and waits
for it to start. Then it looks for the text that belongs on that app's page.
An app that answers but shows an error counts as a failure.

App URLs and their expected text live in apps.txt next to this file.
"""

import re
import sys
import time
from pathlib import Path
from typing import NamedTuple

from playwright.sync_api import Error, sync_playwright

APPS_FILE = Path(__file__).with_name("apps.txt")
WAKE_BUTTON = re.compile(r"get this app back up", re.IGNORECASE)
LOAD_SECONDS = 180  # a sleeping app can take a few minutes to start
STAY_SECONDS = 15  # stay long enough to count as a visit, and for late errors to appear
TRIES = 2


class App(NamedTuple):
    url: str
    expected: list[str]


def load_apps(path: Path = APPS_FILE) -> list[App]:
    """One app per line: `URL | text | more text`. Blank lines and # comment lines are ignored."""
    apps = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        url, *expected = (part.strip() for part in line.split("|"))
        if not expected or not all(expected):
            raise ValueError(f"{path.name}: no expected text for {url}")
        apps.append(App(url, expected))
    return apps


def problem(page, expected: list[str]) -> str | None:
    """What is wrong with the page as it looks now, or None. Streamlit shows the app inside a frame."""
    text, errors = "", 0
    for frame in page.frames:
        try:
            text += " " + frame.locator("body").inner_text(timeout=5_000)
            errors += frame.locator('[data-testid="stException"]').count()
        except Error:  # a frame can be replaced while the app loads
            continue
    if errors:
        return "the app shows an error message"
    text = " ".join(text.split())
    missing = [e for e in expected if e not in text]
    return f"text not found: {missing}" if missing else None


def visit(page, app: App) -> str | None:
    """Open the app, wake it if asleep, and return what is wrong, or None."""
    page.goto(app.url, wait_until="domcontentloaded", timeout=90_000)
    clicked = False
    found = "the page did not load"
    deadline = time.monotonic() + LOAD_SECONDS
    while time.monotonic() < deadline:
        page.wait_for_timeout(2_000)
        button = page.get_by_role("button", name=WAKE_BUTTON)
        if button.count() > 0:
            found = "still asleep"
            if not clicked:
                print(f"[asleep] {app.url} -> clicking wake-up button")
                button.first.click()
                clicked = True
            continue
        found = problem(page, app.expected)
        if found is None or "error" in found:
            break
    page.wait_for_timeout(STAY_SECONDS * 1_000)
    return problem(page, app.expected) if found != "still asleep" else found


def check(browser, app: App) -> str | None:
    """Visit up to TRIES times, so one slow start is not reported as a failure."""
    name = app.url.split("//")[1].split(".")[0]
    for _ in range(TRIES):
        page = browser.new_page()
        try:
            found = visit(page, app)
            page.screenshot(path=f"screenshot-{name}.png", full_page=True)
        except Error as exc:  # keep going with the other apps
            found = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"
        finally:
            page.close()
        if found is None:
            break
    return found


def main() -> int:
    apps = load_apps()
    if not apps:
        print(f"No app URLs found in {APPS_FILE.name}")
        return 1

    failures = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for app in apps:
            found = check(browser, app)
            print(f"[FAILED] {app.url}: {found}" if found else f"[ok]     {app.url}", flush=True)
            if found:
                failures[app.url] = found
        browser.close()

    print(f"\n{len(apps) - len(failures)} of {len(apps)} apps show their page.")
    return 1 if failures else 0  # a failed run makes GitHub email you


if __name__ == "__main__":
    sys.exit(main())
