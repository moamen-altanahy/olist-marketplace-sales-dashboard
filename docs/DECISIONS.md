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

## D-006 - The pipeline deploys, not the host's git build

**Chosen.** The `deploy` job in CI runs `vercel deploy --prod` from the commit the tests just passed on,
after pulling in the `status.json` that the same run wrote. The project's Ignored Build Step is set to
`exit 0`, so the host no longer builds on push: there is one deployer and it has the numbers.

**Rejected.** Letting the host build on push and treating CI as a reporter only.

**Why.** The host's build starts the moment the push lands, minutes before CI can write `status.json`, so
the bundle it produces always carried the previous run's record: the deployed commit and the commit named
in `/status.json` disagreed. Worse, the `deploy` job had been silently doing nothing for weeks - the
`VERCEL_TOKEN` secret was empty, so it printed "the host deploys from the repository itself" and exited 0,
which is why every deployment on this project came from the git integration and the mismatch never went away.

**Cost.** A red CI run now means the site did not move. That is the intended reading: a stale page is
better than a page serving numbers nobody tested. Docs-only pushes are skipped by a gate so they do not
spend a deployment.
