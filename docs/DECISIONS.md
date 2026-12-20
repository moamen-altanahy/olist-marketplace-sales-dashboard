# Technical decisions — Olist dashboard

## D-001 — Payments are not forced to equal revenue plus freight

**Chosen.** The cube reports item revenue, freight and payments as three series; a test checks the payment total
against the payments CSV (R$15,687,157.17).
**Rejected.** Reconciling payments to revenue plus freight so the page shows one consistent total.
**Why.** Vouchers and instalment rows are recorded at order level; forcing equality would require inventing an
allocation per order, which is a fabrication that looks like rigour.
**Cost.** Three totals where a reader expects one, and the page has to explain the difference.

## D-002 — Cleaning rules are counted and published

**Chosen.** 99,441 raw orders, minus 1,234 cancelled or unavailable, minus 297 outside the window, equals 98,207
kept; the numbers are in the README and in the pipeline output.
**Rejected.** A silent filter.
**Why.** The most common lie in a dashboard is the row that disappeared; counting them makes the drop auditable.
**Cost.** The counts have to be updated whenever the source changes.

## D-003 — One cube, computed by the pipeline

**Chosen.** `pipeline.py` joins the six CSVs once into `data/cube.json`; the page and the API read it.
**Rejected.** Querying a database per view.
**Why.** The questions are monthly, per-state and per-category; the cube answers them with no server.
**Cost.** A data refresh means re-running the pipeline and redeploying.

## D-004 — Tests that skip honestly

**Chosen.** Source-level tests skip themselves when `./olist/` is absent; the invariant tests (totals, index ranges,
late <= delivered) always run.
**Rejected.** Shipping the Kaggle CSVs in the repo to make every test run.
**Why.** The licence and the size do not belong in a repository, and a skipped test is honest where a fake fixture
is not.
**Cost.** A CI run without the raw files proves less than a local run with them, and the README says so.

## D-005 — Numbers on the status page come from the run

**Chosen.** `status.json` is written from the test, e2e and load outputs and rendered by the status page.
**Rejected.** Typed numbers.
**Why.** The page must describe the deployed code.
**Cost.** CI needs write permission, and the commit carrying the numbers deploys.

## Limits of the free tier

- No restore drill recorded.
- No staging deployment with its own database.
- Source-level tests depend on data the repo does not ship.
