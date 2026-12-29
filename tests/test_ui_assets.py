"""The page's own assets: the compiled TypeScript it loads, and the tag that loads it.

The dashboard's browser code lives in ui/src as TypeScript and is compiled into app/static. These
tests check the wiring the browser depends on, not the formatting rules (those are tested in
ui/test/format.test.ts, which CI runs before this suite).
"""
from fastapi.testclient import TestClient

from app import main
from app.ui import PAGE

client = TestClient(main.app)


def test_the_page_loads_the_compiled_module():
    assert "<script type='module' src='/static/app.js'></script>" in PAGE


def test_the_page_has_no_inline_script_left():
    # The inline copy is what the TypeScript replaced; a leftover would run the old code as well.
    assert "<script>" not in PAGE


def test_the_module_is_served_as_javascript():
    response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    body = response.text
    assert len(body) > 100
    # the entry point imports the two panels it wires, which is what makes it a module rather than a snippet
    assert "./dashboard.js" in body and "./notes.js" in body


def test_every_module_the_page_needs_is_served():
    for name in ("dashboard.js", "format.js", "notes.js"):
        response = client.get(f"/static/{name}")
        assert response.status_code == 200, name


def test_the_demo_page_may_run_its_own_script():
    """The demo page is a document, so it needs the page policy; the JSON policy blocks its script."""
    response = client.get("/demo")
    assert response.status_code == 200
    policy = response.headers["content-security-policy"]
    assert "script-src 'self' 'unsafe-inline'" in policy
    assert "default-src 'none'" not in policy


def test_the_json_api_keeps_the_strict_policy():
    response = client.get("/api/health")
    assert "default-src 'none'" in response.headers["content-security-policy"]
