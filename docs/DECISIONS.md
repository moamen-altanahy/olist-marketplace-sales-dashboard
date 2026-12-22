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

## Security, and exactly what is true on the serving build

**Permissions.** The write route (`POST /api/state-notes`) and the audit route are the guarded ones. The audit
route needs `X-Admin-Key`, compared in constant time; with no key configured it stays shut rather than
open. The read routes are public on purpose: this is a published analysis, not a private one.

**Rate limiting.** 10 writes per 10 minutes per client, counted in process. The refusal is a 429; the 429 carries Retry-After.

**Validation.** A write with a missing or out-of-range field is refused before it touches the database,
with the field named in the answer, and a test pins that refusal.

**Audit log.** Every accepted write inserts a row in `audit_log` with the actor, the action, the entity,
the IP and the request id, in the same transaction as the change. The table is append-only by trigger:
an UPDATE or DELETE raises. The full log is readable only with the admin key.

**The public summary.** A redacted view was added so that a stranger can see that writes are recorded
without holding the key. On 9654ae3, the public summary at /api/audit/summary answers 500 on that build; the cause is a dict-row read and the fix is committed.

**What is proven, and by what.** The end-to-end suite calls the guarded route without a key and asserts
the 401, writes once and asserts the audit row exists. That is the claim this repository stands behind;
anything a page says beyond it is a claim without a test.

## Public writes, and what guards them

The state-note form is public on purpose: a visitor should be able to try a write. What guards it:

**Rate limit.** 10 writes per 10 minutes per client, answering 429 with Retry-After.

**Spam guard.** A note containing a link is refused with 400; text identical to one already stored is
refused with 409. Both rules are stated on the form.

**Moderation and delete.** `POST /api/state-notes/{id}/hide` hides without destroying the row;
`DELETE /api/state-notes/{id}` removes it. Both need the admin key, and both write an audit row, so
the record of a removal outlives the row.

**Audit.** Every accepted write writes an append-only row with the request id.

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
