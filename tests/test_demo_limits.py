"""The guided demo and the limits endpoint are the parts of item 8 a visitor can touch."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_the_limits_endpoint_answers_even_without_a_database():
    r = client.get("/api/limits")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] in ("database", "configuration")
    assert body["limits"] and all("key" in row and "value" in row for row in body["limits"])


def test_the_demo_has_a_probe_for_every_ugly_case():
    r = client.get("/demo")
    assert r.status_code == 200
    for probe in ("permission", "validation", "boundary", "duplicate", "empty", "rollback", "health"):
        assert 'data-probe="%s"' % probe in r.text, probe


def test_the_demo_says_that_pressing_every_button_leaves_nothing_behind():
    r = client.get("/demo")
    assert "leaves no data behind" in r.text
