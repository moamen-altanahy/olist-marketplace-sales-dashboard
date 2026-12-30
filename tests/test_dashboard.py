"""The analytics dashboard: its own routes, its own page, and levels that add up.

These hold the contract the page relies on: the page is its own route in English with no CDN, the
summary matches the published cube, a level under the total sums back to it, growth is only claimed
when there is a full window before this one, and the Power BI export is a file Excel can open.
"""
import os

import pytest
from fastapi.testclient import TestClient

from app import aggregates, main as main_mod

needs_db = pytest.mark.skipif(not aggregates.enabled(), reason="DATABASE_URL is not set")
client = TestClient(main_mod.app)


def test_the_dashboard_page_is_its_own_route_in_english():
    r = client.get("/dashboard")
    assert r.status_code == 200
    body = r.text
    assert '<html lang="en"' in body
    for marker in ('id="segments"', 'id="treeSvg"', 'id="pChart"', 'id="lang-ar"', 'id="replay"',
                   "/api/dash/summary", "/api/dash/children", "/api/dash/trend"):
        assert marker in body, marker
    assert "cdn" not in body.lower(), "the page must not depend on a CDN"


@needs_db
def test_meta_lists_the_published_months():
    r = client.get("/api/dash/meta")
    assert r.status_code == 200
    body = r.json()
    assert len(body["months"]) == 20
    assert body["months"][0] == "2017-01"
    assert body["months"][-1] == "2018-08"
    assert "Olist" in body["source"]["name"]


@needs_db
def test_the_summary_matches_the_cube():
    k = client.get("/api/dash/summary").json()["kpis"]
    assert k["orders"] == 97910
    assert round(k["revenue"], 2) == 13449529.68
    assert k["delivered"] == 96203
    assert k["late"] == 7822
    assert k["delivered_pct"] == round(96203 / 97910 * 100, 2)


@needs_db
def test_a_level_sums_back_to_the_total():
    total = client.get("/api/dash/summary").json()["kpis"]["revenue"]
    rows = client.get("/api/dash/children", params={"by": "state", "limit": 60}).json()["rows"]
    assert len(rows) > 5
    assert abs(sum(r["revenue"] for r in rows) - total) < 1.0


@needs_db
def test_a_level_under_one_state_is_smaller_than_the_whole():
    whole = client.get("/api/dash/children", params={"by": "category", "limit": 60}).json()["rows"]
    inside = client.get("/api/dash/children", params={"by": "category", "state": "SP", "limit": 60}).json()["rows"]
    assert inside, "SP has categories"
    assert sum(r["revenue"] for r in inside) < sum(r["revenue"] for r in whole)


@needs_db
def test_growth_is_only_claimed_against_a_full_window():
    # the first window has nothing before it, so no growth is invented
    first = client.get("/api/dash/children", params={"by": "state", "frm": "2017-01", "to": "2017-06"}).json()["rows"]
    assert all(r["growth_pct"] is None for r in first)
    # a later window does have one, and the number is the change on it
    later = client.get("/api/dash/children", params={"by": "state", "frm": "2018-01", "to": "2018-06"}).json()["rows"]
    sp = [r for r in later if r["key"] == "SP"][0]
    assert sp["growth_pct"] is not None and sp["prev_revenue"]
    assert round((sp["revenue"] - sp["prev_revenue"]) / sp["prev_revenue"] * 100, 2) == sp["growth_pct"]


@needs_db
def test_a_category_level_does_not_claim_a_delivery_rate():
    rows = client.get("/api/dash/children", params={"by": "category", "limit": 3}).json()["rows"]
    assert rows
    assert all("delivered_pct" not in r for r in rows), "item revenue has no delivery figures"


def test_children_refuses_a_dimension_it_cannot_group_by():
    assert client.get("/api/dash/children", params={"by": "nope"}).status_code == 400


@needs_db
def test_the_powerbi_export_is_a_file_excel_can_open():
    r = client.get("/api/dash/powerbi/fact_orders.csv")
    assert r.status_code == 200
    assert r.text.startswith("\ufeff"), "Excel needs the BOM to read the accents"
    head = r.text.lstrip("\ufeff").splitlines()[0]
    assert head == "state,orders,delivered,late,revenue"
    assert client.get("/api/dash/powerbi/nope.csv").status_code == 404
