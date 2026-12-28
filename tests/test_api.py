"""The dashboard API's behaviour, tested against the real app and the real cube."""
import json
import os

import pytest

from app import main, state_notes


def note_row(state="SP", body="Freight is the story here"):
    return {"id": 1, "state": state, "body": body, "created_at": "2026-12-08T10:00:00+00:00"}


# Every test below that reads the cube needs Postgres: the cube lives there, and without a database
# the app answers 503 by design. Without one they skip with that reason instead of failing, so a
# local run is green or honest. CI sets DATABASE_URL, so they run there.
needs_db = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"),
    reason="needs Postgres: the cube is read from the database, and without one the app answers 503 by design",
)

# The published cube is the reference the API has to agree with; the app itself never reads it.
PUBLISHED = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        "data", "cube.json"), encoding="utf-8"))


# --------------------------------------------------------------- error handling
@needs_db
def test_health_reports_the_dataset(client):
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["checks"]["db"]["ok"] is True
    assert body["orders"] == PUBLISHED["raw"]["orders"]


def test_every_answer_carries_a_request_id(client):
    assert len(client.get("/api/health").headers["X-Request-ID"]) == 16


def test_a_safe_client_request_id_is_kept(client):
    response = client.get("/api/health", headers={"X-Request-ID": "abc123def456"})
    assert response.headers["X-Request-ID"] == "abc123def456"


def test_a_hostile_request_id_is_replaced(client):
    response = client.get("/api/health", headers={"X-Request-ID": "<script>alert(1)</script>"})
    assert "<" not in response.headers["X-Request-ID"]
    assert len(response.headers["X-Request-ID"]) == 16


@needs_db
def test_an_unexpected_failure_answers_json_with_the_request_id(monkeypatch):
    from fastapi.testclient import TestClient

    def boom(*_args, **_kwargs):
        raise RuntimeError("cube on fire")

    monkeypatch.setattr(main, "compute_cached", boom)
    client = TestClient(main.app, raise_server_exceptions=False)
    response = client.get("/api/overview")
    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "server_error"
    assert body["request_id"] in body["detail"]
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_an_unknown_path_is_a_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.headers["X-Request-ID"]


# ------------------------------------------------------------------- security
def test_security_headers_on_every_answer(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "geolocation=()" in response.headers["Permissions-Policy"]
    assert response.headers["Strict-Transport-Security"].startswith("max-age=31536000")


def test_the_page_policy_allows_its_own_inline_code(client):
    policy = client.get("/").headers["Content-Security-Policy"]
    assert "script-src 'self' 'unsafe-inline'" in policy
    assert "frame-ancestors 'none'" in policy


def test_the_json_policy_is_strict(client):
    assert client.get("/api/overview").headers["Content-Security-Policy"].startswith("default-src 'none'")


def test_a_cross_site_write_is_refused(client):
    response = client.post(
        "/api/state-notes",
        json={"state": "SP", "body": "من برّه"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "cross_site_request"


def test_notes_are_limited_per_client(client, monkeypatch):
    monkeypatch.setattr(state_notes, "enabled", lambda: True)
    monkeypatch.setattr(state_notes, "add_note", lambda state, body: note_row(state, body))
    codes = [
        client.post("/api/state-notes", json={"state": "SP", "body": "سبب التحرك"}).status_code
        for _ in range(12)
    ]
    assert 429 in codes
    last = client.post("/api/state-notes", json={"state": "SP", "body": "سبب التحرك"})
    assert last.status_code == 429
    assert int(last.headers["Retry-After"]) > 0


# ------------------------------------------------------------------- the cube
@needs_db
def test_the_default_overview_matches_the_dataset_total(client):
    body = client.get("/api/overview").json()
    assert body["kpi"]["orders"] == PUBLISHED["raw"]["orders"]
    assert len(body["monthly"]) == 20
    assert body["states"] and body["categories"] and body["payments"]


@needs_db
def test_a_state_filter_narrows_the_numbers(client):
    full = client.get("/api/overview").json()
    part = client.get("/api/overview", params={"state": "SP"}).json()
    assert 0 < part["kpi"]["orders"] < full["kpi"]["orders"]
    assert [s["state"] for s in part["states"]] == ["SP"]


@needs_db
def test_a_month_range_keeps_only_those_months(client):
    body = client.get("/api/overview", params={"frm": "2017-05", "to": "2017-07"}).json()
    assert [m["month"] for m in body["monthly"]] == ["2017-05", "2017-06", "2017-07"]
    assert body["kpi"]["from"] == "2017-05" and body["kpi"]["to"] == "2017-07"


@needs_db
def test_an_unknown_state_is_refused_with_the_valid_ones(client):
    response = client.get("/api/overview", params={"state": "ZZ"})
    assert response.status_code == 400
    assert "SP" in response.json()["detail"]


@needs_db
def test_an_impossible_month_is_refused(client):
    assert client.get("/api/overview", params={"frm": "2016-01"}).status_code == 400


@needs_db
def test_the_same_filters_are_built_once():
    first = main.compute_cached("ALL", "", "")
    second = main.compute_cached("ALL", "", "")
    assert first is second


@needs_db
def test_overview_answers_304_to_a_repeat_visit(client):
    first = client.get("/api/overview")
    second = client.get("/api/overview", headers={"If-None-Match": first.headers["ETag"]})
    assert second.status_code == 304
    assert second.content == b""


@needs_db
def test_meta_answers_304_to_a_repeat_visit(client):
    first = client.get("/api/meta")
    second = client.get("/api/meta", headers={"If-None-Match": first.headers["ETag"]})
    assert second.status_code == 304


# ------------------------------------------------------------------ downloads
@needs_db
def test_the_states_csv_is_a_download(client):
    response = client.get("/api/states.csv", params={"state": "SP"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=states.csv" in response.headers["content-disposition"]
    lines = response.text.lstrip("\ufeff").strip().splitlines()
    assert lines[0] == "state,orders,item_revenue,late_deliveries,delivered,late_rate"
    assert len(lines) == 2


@needs_db
def test_the_monthly_csv_matches_the_filter(client):
    body = client.get("/api/overview", params={"frm": "2018-01", "to": "2018-03"}).json()
    rows = client.get("/api/monthly.csv", params={"frm": "2018-01", "to": "2018-03"}).text
    lines = rows.lstrip("\ufeff").strip().splitlines()
    assert len(lines) - 1 == len(body["monthly"]) == 3


@needs_db
def test_the_categories_csv_lists_the_top_lines(client):
    lines = client.get("/api/categories.csv").text.lstrip("\ufeff").strip().splitlines()
    assert lines[0] == "category,item_revenue,items"
    assert len(lines) > 20


# ------------------------------------------------------------------ state notes
def test_notes_answer_503_when_no_database_is_configured(client, monkeypatch):
    # CI runs against a real database, so the unconfigured case is simulated rather than assumed
    monkeypatch.setattr(state_notes, "enabled", lambda: False)
    assert client.get("/api/state-notes").status_code == 503


@needs_db
def test_a_note_on_an_unknown_state_is_refused(client, monkeypatch):
    monkeypatch.setattr(state_notes, "enabled", lambda: True)
    assert client.post("/api/state-notes", json={"state": "ZZ", "body": "سبب التحرك"}).status_code == 400


@needs_db
def test_a_note_that_is_too_short_is_refused(client, monkeypatch):
    monkeypatch.setattr(state_notes, "enabled", lambda: True)
    assert client.post("/api/state-notes", json={"state": "SP", "body": "ا"}).status_code == 400


@needs_db
def test_a_saved_note_comes_back_with_the_state_numbers(client, monkeypatch):
    monkeypatch.setattr(state_notes, "enabled", lambda: True)
    monkeypatch.setattr(state_notes, "add_note", lambda state, body: note_row(state, body))
    response = client.post("/api/state-notes", json={"state": "SP", "body": "  تأخر   التوصيل  "})
    assert response.status_code == 201
    body = response.json()
    assert body["body"] == "تأخر التوصيل"
    assert body["orders"] > 0 and body["revenue"] > 0


@needs_db
def test_the_note_list_carries_the_state_numbers(client, monkeypatch):
    monkeypatch.setattr(state_notes, "enabled", lambda: True)
    monkeypatch.setattr(state_notes, "list_notes", lambda: [note_row()])
    note = client.get("/api/state-notes").json()["notes"][0]
    assert note["state"] == "SP" and note["orders"] > 0


@needs_db
def test_the_page_carries_the_what_changed_badge(client):
    body = client.get("/").text
    assert "upgrade-badge" in body
    badge = body.split('id="upgrade-badge"', 1)[1].split("</script>", 1)[0]
    # the chip carries no typed count: it reads this app's own status.json, so it cannot drift
    assert "fetch('/status.json'" in badge
    assert '"tests":' not in badge
    assert "what changed" in body
