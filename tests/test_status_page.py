"""The status page is the record of the standard, so its shape is tested: one row per item of the
client's nine, in his order, and a row with no evidence reading Pending instead of green."""
from __future__ import annotations

import json
import re

import pytest

from app import status_page

BASE = {
    "name_en": "App",
    "name_ar": "تطبيق",
    "repo": "https://github.com/moamen-altanahy/app",
    "live": "https://app.vercel.app",
    "data_path": "/api/summary",
    "cache_text": "cache: the payload is loaded once per process",
    "audit_text": "admin key on the write route, write rate limit",
    "staging": "",
    "db_check": lambda: None,
    "seed_query": lambda: 120,
    "index_query": lambda: 7,
    "errors_query": lambda: 0,
}

PROVEN = {
    "generated": True, "runId": "999", "runUrl": "https://github.com/x/y/actions/runs/999",
    "branch": "main", "commit": "abcdef1234",
    "tests": {"unit": 20, "e2e": 10, "total": 30, "failed": 0},
    "coverage": {"lines": 71.4, "files": 12},
    "load": {"p95Ms": 23.5, "requests": 300},
    "security": {"proven": True}, "restore": {"proven": True, "tables": 5},
}

TITLES = ["Database and API", "Tests and coverage", "CI/CD and staging", "Security", "Performance",
          "Monitoring and restore", "Documentation", "Seed data and limits", "Demo video and case study"]


@pytest.fixture()
def status_file(tmp_path, monkeypatch):
    def write(contents):
        path = tmp_path / "status.json"
        path.write_text(json.dumps(contents), encoding="utf-8")
        monkeypatch.setenv("STATUS_FILE", str(path))
        return path

    return write


def test_one_row_per_item_of_the_standard_in_his_order(status_file):
    status_file(PROVEN)
    html = status_page.render(dict(BASE))
    assert html.count("<tr>") == 9
    found = re.findall(r"<b>([^<]+)</b>", html)
    assert found == TITLES


def test_a_row_with_no_evidence_reads_pending(status_file):
    status_file({"generated": False})
    html = status_page.render(dict(BASE, staging=""))
    assert "Pending: no test run has been recorded" in html
    assert "Pending: the end-to-end run has not yet proven the refusal and the audit row" in html
    assert "Pending: no load test number in this run" in html
    assert "staging: not deployed yet" in html


def test_the_database_row_goes_bad_when_the_database_does_not_answer(status_file):
    status_file(PROVEN)

    def broken():
        raise RuntimeError("no db")

    html = status_page.render(dict(BASE, db_check=broken))
    assert "Pending: the database did not answer on this request" in html


def test_a_failing_test_run_is_red_and_missing_coverage_is_pending(status_file):
    status_file(dict(PROVEN, tests={"unit": 20, "e2e": 10, "total": 30, "failed": 3}))
    html = status_page.render(dict(BASE))
    assert '<td class="v bad">20 unit + 10 end-to-end passing, 3 failing' in html

    status_file(dict(PROVEN, coverage={"lines": None, "files": 0}))
    html = status_page.render(dict(BASE))
    assert "coverage: Pending - the coverage step reported no table in this run" in html
    assert "100% of lines" not in html


def test_the_staging_host_is_named_only_when_it_serves(status_file):
    status_file(PROVEN)
    html = status_page.render(dict(BASE, staging="https://app-staging.onrender.com"))
    assert "app-staging.onrender.com" in html
    assert "this host sleeps when idle" in html
    assert "http" not in status_page._staging_text("")


def test_the_seed_row_states_the_count_and_not_a_file_name(status_file):
    status_file(PROVEN)
    html = status_page.render(dict(BASE))
    row = next(r for r in html.split("<tr>") if "Seed data and limits" in r)
    assert "120 rows seeded" in row
    assert "scripts/" not in row.split('<td class="e">')[0]


def test_the_video_row_names_what_is_missing(status_file):
    status_file(PROVEN)
    html = status_page.render(dict(BASE))
    row = next(r for r in html.split("<tr>") if "Demo video and case study" in r)
    assert "walkthrough video" in row


def test_an_impossible_test_triple_reads_pending_with_the_reason(status_file):
    broken = dict(PROVEN)
    broken["tests"] = {"unit": 33, "e2e": 0, "total": 33, "passed": 33, "failed": 3, "valid": False,
                       "reason": "the counts cannot all be true: 33 passed + 3 failed out of 33"}
    status_file(broken)
    html = status_page.render(dict(BASE, staging=""))
    assert "Pending: the counts cannot all be true" in html
    assert "33 unit" not in html
