"""End-to-end checks against a running deployment of the app.

    python tests/e2e.py http://127.0.0.1:8000

Prints one line per check and a RESULT line the pipeline parses. Exit code 1 on any failure.
"""
import sys

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
passed = 0
failed = 0


def check(name, fn):
    global passed, failed
    try:
        fn()
        passed += 1
        print("PASS " + name)
    except Exception as exc:  # noqa: BLE001
        failed += 1
        print("FAIL {} :: {}".format(name, exc))


def get(path, **kw):
    return httpx.get(BASE + path, timeout=20, **kw)


def test_health():
    r = get("/api/health")
    assert r.status_code in (200, 503), r.status_code
    body = r.json()
    assert "checks" in body and "db" in body["checks"], body
    assert body["ok"] == body["checks"]["db"]["ok"], "health and its own check disagree"


def test_status():
    r = get("/api/ops/status")
    assert r.status_code == 200, r.status_code
    body = r.json()
    assert "ci" in body and "live" in body, body


def test_status_page():
    r = get("/status")
    assert r.status_code == 200, r.status_code
    assert "Status" in r.text and "Tests and coverage" in r.text


def test_summary():
    r = get("/api/overview")
    assert r.status_code == 200, r.status_code
    assert isinstance(r.json(), dict) and r.json(), "empty summary"


def test_unknown_filter_is_refused():
    r = get("/api/overview?state=ZZ")
    assert r.status_code == 400, r.status_code


def test_unknown_route_is_404():
    r = get("/api/definitely-not-a-route")
    assert r.status_code == 404, r.status_code


def test_request_id_is_echoed():
    r = get("/api/overview", headers={"x-request-id": "e2e-request-id"})
    assert r.headers.get("x-request-id") == "e2e-request-id", r.headers.get("x-request-id")


def test_security_headers():
    r = get("/api/overview")
    assert r.headers.get("x-content-type-options") == "nosniff", r.headers
    assert r.headers.get("x-frame-options") == "DENY", r.headers


def test_audit_log():
    """A create writes an audit row; the route that reads it refuses an outsider."""
    import os

    post = httpx.post(BASE + "/api/state-notes", json={"state": "SP", "body": "e2e audit probe"},
                      timeout=20, headers={"X-Request-ID": "e2e-audit"})
    assert post.status_code == 201, "create answered {}".format(post.status_code)
    note_id = post.json().get("id")
    closed = get("/api/audit")
    assert closed.status_code == 401, "audit without the admin key answered {}".format(closed.status_code)
    key = os.environ.get("ADMIN_KEY", "")
    assert key, "ADMIN_KEY is not set for this run"
    opened = get("/api/audit", headers={"X-Admin-Key": key})
    assert opened.status_code == 200, "audit with the key answered {}".format(opened.status_code)
    rows = opened.json().get("entries", [])
    row = next((r for r in rows if r.get("entity") == "state_note" and str(r.get("entity_id")) == str(note_id)), None)
    assert row is not None, "no audit row for the note just created"
    assert row.get("request_id") and row.get("at"), "audit row without a request id or a timestamp"
    print("SECURITY: refusal proven and audit row present")


def test_error_sink():
    """The browser report is stored in this project's own database and counted back."""
    empty = httpx.post(BASE + "/api/errors", json={}, timeout=20)
    assert empty.status_code == 400, empty.status_code
    sent = httpx.post(BASE + "/api/errors", json={"message": "e2e probe", "url": "/"}, timeout=20)
    assert sent.status_code == 202, sent.status_code
    summary = get("/api/errors/summary")
    assert summary.status_code == 200, summary.status_code
    assert (summary.json().get("count") or 0) >= 1, summary.text


def test_status_json_allows_the_portfolio_origin():
    """The portfolio page reads this file from another origin, so the browser must be allowed to."""
    r = get("/status.json", headers={"Origin": "https://moamen-altanahy.github.io"})
    assert r.status_code == 200, r.status_code
    assert r.headers.get("access-control-allow-origin") == "https://moamen-altanahy.github.io", r.headers.get("access-control-allow-origin")
    body = r.json()
    assert "ci" in body and "live" in body, sorted(body)


for name, fn in [
    ("health checks the database", test_health),
    ("status endpoint carries the CI numbers", test_status),
    ("status page renders", test_status_page),
    ("/api/overview answers", test_summary),
    ("an unknown state filter is refused", test_unknown_filter_is_refused),
    ("an unknown route is 404", test_unknown_route_is_404),
    ("the request id is echoed", test_request_id_is_echoed),
    ("the security headers are set", test_security_headers),
    ("SECURITY: audit row and admin-only read", test_audit_log),
    ("an error report is stored and counted", test_error_sink),
    ("status.json allows the portfolio origin", test_status_json_allows_the_portfolio_origin),
]:
    check(name, fn)

print("RESULT: {} passed, {} failed".format(passed, failed))
sys.exit(1 if failed else 0)
