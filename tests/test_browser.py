"""The browser suite: the dashboard page a visitor opens, driven in a real Chromium.

The other suites talk HTTP. This one loads the served page, waits for the page's own fetch to
replace the loading placeholders with the KPIs and tables, changes the state filter the way a
visitor would, and asks for one of the CSV links the page renders. It needs a running server
(BASE_URL, default http://127.0.0.1:8000) and is marked `browser` so the plain coverage run does
not try to start one.
"""
import os

import pytest

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TITLE = "لوحة مبيعات سوق أولست"

pytestmark = pytest.mark.browser

sync_api = pytest.importorskip(
    "playwright.sync_api", reason="the browser suite needs the playwright package"
)


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(base_url=BASE)
        pg = context.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.failures = errors
        yield pg
        browser.close()


def _wait_for_kpis(page):
    page.wait_for_selector("#kpis .kpi b", state="attached", timeout=25000)
    for _ in range(100):
        text = page.locator("#kpis .kpi b").first.inner_text().strip()
        if text and text != "…":
            return text
        page.wait_for_timeout(250)
    raise AssertionError(f"the KPI stayed at the loading placeholder: {text!r}")


def test_the_page_renders_its_title(page):
    response = page.goto("/", wait_until="domcontentloaded")
    assert response is not None and response.status == 200
    assert TITLE in page.title()
    page.wait_for_selector("h1", state="visible", timeout=20000)


def test_the_kpis_and_tables_are_filled_by_the_page(page):
    page.goto("/", wait_until="domcontentloaded")
    value = _wait_for_kpis(page)
    assert any(ch.isdigit() for ch in value), f"the orders KPI reads {value!r}"
    page.wait_for_selector("#tables table", state="attached", timeout=25000)
    assert page.locator("#tables table").count() >= 1


def test_the_state_filter_reloads_the_dashboard(page):
    page.goto("/", wait_until="domcontentloaded")
    _wait_for_kpis(page)
    page.select_option("#state", "SP")
    page.wait_for_timeout(1500)
    value = _wait_for_kpis(page)
    assert any(ch.isdigit() for ch in value)
    assert page.locator("#tables table").count() >= 1


def test_a_download_link_the_page_renders_answers_with_csv(page):
    page.goto("/", wait_until="domcontentloaded")
    _wait_for_kpis(page)
    link = page.locator("#dls a.dl").first
    link.wait_for(state="visible", timeout=25000)
    href = link.get_attribute("href")
    assert href and href.startswith("/api/")
    response = page.request.get(href)
    assert response.status == 200
    assert "csv" in (response.headers.get("content-type") or "").lower()


def test_the_page_leaves_no_script_errors(page):
    page.goto("/", wait_until="domcontentloaded")
    _wait_for_kpis(page)
    assert page.failures == [], "\n".join(page.failures)
