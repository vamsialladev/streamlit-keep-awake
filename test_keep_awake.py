"""Tests for the list and the page check. They use made-up pages, so no app is visited."""

import pytest
from playwright.sync_api import sync_playwright

import keep_awake as k


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def framed(browser, body):
    """A page with the app inside a frame, as on Streamlit Community Cloud."""
    page = browser.new_page()
    page.set_content(f"<p>shell</p><iframe srcdoc='{body}'></iframe>")
    page.frames[1].wait_for_load_state()
    return page


def test_the_real_list_is_complete():
    apps = k.load_apps()
    assert len(apps) == len({a.url for a in apps}) and len(apps) >= 18
    assert all(a.url.startswith("https://") and a.url.endswith(".streamlit.app") and a.expected for a in apps)


def test_comments_blank_lines_and_windows_line_ends(tmp_path):
    f = tmp_path / "apps.txt"
    f.write_bytes(b"# note\r\n\r\nhttps://a.streamlit.app | Title | $5\r\n")
    assert k.load_apps(f) == [k.App("https://a.streamlit.app", ["Title", "$5"])]


def test_an_app_without_expected_text_is_refused(tmp_path):
    f = tmp_path / "apps.txt"
    f.write_text("https://a.streamlit.app\n")
    with pytest.raises(ValueError, match="no expected text"):
        k.load_apps(f)


def test_page_with_its_text_is_fine(browser):
    assert k.problem(framed(browser, "<h1>My\n app</h1><p>$5</p>"), ["My app", "$5"]) is None


def test_page_without_its_text_fails(browser):
    assert "text not found" in k.problem(framed(browser, "<h1>Something else</h1>"), ["My app"])


def test_error_on_the_page_fails_even_with_the_right_title(browser):
    body = '<h1>My app</h1><div data-testid="stException">OperationalError</div>'
    assert "error message" in k.problem(framed(browser, body), ["My app"])


def test_visit_reports_an_app_that_stays_asleep(browser, monkeypatch):
    monkeypatch.setattr(k, "LOAD_SECONDS", 5)
    monkeypatch.setattr(k, "STAY_SECONDS", 0)
    page = browser.new_page()
    url = "https://a.streamlit.app"
    page.route("**/*", lambda r: r.fulfill(
        content_type="text/html", body="<h1>My app</h1><button>Yes, get this app back up!</button>"))
    assert k.visit(page, k.App(url, ["My app"])) == "still asleep"
