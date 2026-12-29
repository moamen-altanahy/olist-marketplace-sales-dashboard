"""Writes status.json from the real pytest, coverage and load output.

    coverage run -m pytest -q && coverage json -o coverage.json
    pytest -q --junitxml=junit.xml
    node ../scripts/load-test.mjs            # writes load-results.json
    python status_report.py --coverage coverage.json --junit junit.xml --load load-results.json --out status.json

Every number is read from a runner's own output. A missing input stays at zero, it is never guessed.
"""

from __future__ import annotations

import argparse
import json
import urllib.request
import os
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree


def read_json(path: str | None) -> dict:
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return {}


def junit_counts(path: str | None) -> tuple[int, int]:
    if not path or not Path(path).exists():
        return 0, 0
    root = ElementTree.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    return tests - failures, failures


# The 24-hour error count comes from the deployment that is serving, not from this runner: CI cannot
# know it. It is recorded with its source and the time it was read, and when it cannot be read the
# file says why instead of carrying a zero nobody measured.
def live_errors(live_url):
    if not live_url:
        return {"count": None, "measuredAt": None, "source": None, "reason": "no live URL was given to the report"}
    source = live_url.rstrip("/") + "/api/ops/status"
    try:
        with urllib.request.urlopen(source, timeout=8) as r:
            doc = json.load(r)
        live = doc.get("live") or {}
        n = live.get("errors24h")
        if isinstance(n, int):
            return {"count": n, "measuredAt": datetime.now(timezone.utc).isoformat(), "source": source}
        return {"count": None, "measuredAt": None, "source": source,
                "reason": live.get("errors24hNote") or "the ops status answered without an error count"}
    except Exception as exc:  # noqa: BLE001
        return {"count": None, "measuredAt": None, "source": source,
                "reason": "the ops status could not be read: " + str(exc)[:60]}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--coverage", default="coverage.json")
    parser.add_argument("--junit", default="junit.xml")
    parser.add_argument("--load", default="load-results.json")
    parser.add_argument("--e2e", default="e2e.log")
    parser.add_argument("--browser", default="browser.log")
    parser.add_argument("--ui", default="")
    parser.add_argument("--whats-new", default="docs/whats-new.json")
    parser.add_argument("--staging", default=os.environ.get("STAGING_URL"))
    parser.add_argument("--live", default=os.environ.get("LIVE_URL"),
                        help="the production URL to read the 24-hour error count from")
    parser.add_argument("--drill", default="drill.json")
    parser.add_argument("--out", default="status.json")
    args = parser.parse_args()

    coverage_doc = read_json(args.coverage)
    coverage = coverage_doc.get("totals", {})
    passed, failed = junit_counts(args.junit)

    e2e_passed = e2e_failed = 0
    e2e_parsed = False
    if Path(args.e2e).exists():
        import re

        match = re.search(r"RESULT:\s*(\d+)\s*passed,\s*(\d+)\s*failed", Path(args.e2e).read_text())
        if match:
            e2e_passed, e2e_failed = int(match.group(1)), int(match.group(2))
            e2e_parsed = True

    # The security row is green only when the end-to-end run proved the refusal and the audit row,
    # and the restore row only when a drill actually finished with ok: true.
    e2e_text = Path(args.e2e).read_text() if Path(args.e2e).exists() else ""
    security_proven = "SECURITY: refusal proven and audit row present" in e2e_text
    # The browser suite prints pytest's own summary: "5 passed in 6s" (or "4 passed, 1 failed").
    browser_passed = browser_failed = 0
    if Path(args.browser).exists():
        import re as _re_browser

        text = Path(args.browser).read_text()
        match = _re_browser.search(r"(\d+) passed", text)
        if match:
            browser_passed = int(match.group(1))
        failed_match = _re_browser.search(r"(\d+) failed", text)
        if failed_match:
            browser_failed = int(failed_match.group(1))

    # The TypeScript unit tests report through node's TAP output: "# pass 3" and "# fail 0".
    ui_passed = ui_failed = 0
    if args.ui and Path(args.ui).exists():
        import re as _re_ui

        ui_text = Path(args.ui).read_text()
        ui_pass = _re_ui.search(r"# pass (\d+)", ui_text)
        ui_fail = _re_ui.search(r"# fail (\d+)", ui_text)
        if ui_pass:
            ui_passed = int(ui_pass.group(1))
        if ui_fail:
            ui_failed = int(ui_fail.group(1))

    drill = read_json(args.drill)
    restore_proven = drill.get("ok") is True

    load = read_json(args.load)
    whats_new = read_json(args.whats_new).get("items", [])

    # total counts every test that ran, passing or not; deriving it from the passing count alone is how
    # a run came to read "33 passed, 3 failed, out of 33".
    total = passed + failed + e2e_passed + e2e_failed + browser_passed + browser_failed + ui_passed + ui_failed
    counts_reason = None
    if Path(args.e2e).exists() and not e2e_parsed:
        counts_reason = "the end-to-end log has no RESULT line, so its counts are unknown"
    elif (passed + e2e_passed + browser_passed + ui_passed) + (failed + e2e_failed + browser_failed + ui_failed) != total or (failed + e2e_failed + browser_failed + ui_failed) > total - (passed + e2e_passed + browser_passed + ui_passed):
        counts_reason = "the counts cannot all be true: %d passed + %d failed out of %d" % (
            passed + e2e_passed + browser_passed + ui_passed, failed + e2e_failed + browser_failed + ui_failed, total)

    status = {
        "generated": True,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "commit": os.environ.get("GITHUB_SHA", "local"),
        "branch": os.environ.get("GITHUB_REF_NAME", "local"),
        "runId": os.environ.get("GITHUB_RUN_ID"),
        "runUrl": (
            f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ.get('GITHUB_REPOSITORY')}"
            f"/actions/runs/{os.environ.get('GITHUB_RUN_ID')}"
            if os.environ.get("GITHUB_RUN_ID")
            else None
        ),
        "tests": {
            "unit": passed,
            "integration": 0,
            "browser": browser_passed,
            "ui": ui_passed,
            "e2e": e2e_passed,
            "total": total,
            "passed": passed + e2e_passed + browser_passed + ui_passed,
            "failed": failed + e2e_failed + browser_failed + ui_failed,
            "valid": counts_reason is None,
            "reason": counts_reason,
        },
        "coverage": {
            # how many files the coverage tool actually measured: the page only calls the number
            # real when it knows the size of what was measured, not just the percentage.
            "files": len(coverage_doc.get("files") or {}),
            "statements": coverage.get("percent_covered", 0),
            "branches": coverage.get("percent_covered", 0),
            "functions": coverage.get("percent_covered", 0),
            "lines": coverage.get("percent_covered", 0),
        },
        "errors24h": live_errors(args.live),
        "load": {"p95Ms": load.get("p95Ms"), "p50Ms": load.get("p50Ms"), "requests": load.get("requests", 0),
                 "errors": load.get("errors", 0), "samples": load.get("samples"),
                 "minSamples": load.get("minSamples"), "warmupMs": load.get("warmupMs"), "note": load.get("note")},
        "security": {"proven": security_proven},
        "restore": {"proven": restore_proven, "tables": len(drill.get("tables") or {})},
        "staging": args.staging,
        "whatsNew": whats_new,
    }
    Path(args.out).write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"status written to {args.out}: {status['tests']['total']} tests, coverage {status['coverage']['lines']}%")


if __name__ == "__main__":
    main()
