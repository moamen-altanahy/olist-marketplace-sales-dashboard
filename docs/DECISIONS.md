# Technical decisions

## D-001 - Status numbers are a generated file
`scripts/status-report.py` writes `status.json` from the real pytest, coverage, load, end-to-end and
drill output, and CI commits it back with `[skip ci]`. A hand-typed number would drift from the truth,
and the file starts as an empty placeholder rather than another project's numbers.

## D-002 - Health checks the database
`/api/health` connects and runs a query on every call and answers 503 when it fails, and it reports
the row count it read. A health check that cannot fail is decoration.

## D-003 - Backups are proven by a restore
`scripts/backup-restore-drill.py` dumps the database, restores into a scratch database, compares row
counts and drops it. It refuses to run at all when the client's major version does not match the
server's, because a mismatch reads as a restore failure when it is an install problem.

## D-004 - Staging is a second deployment
The `staging` branch deploys the same code to its own URL with its own database, so production data
stays clean for the demo. A preview deployment is not staging: previews answer 302 to Vercel
Authentication on the free plan, so a stranger cannot open one.

## D-005 - The dashboard reads the database, not a data file
Every figure on the page is a SQL query over the fact tables. The published cube
(`data/cube.json`) is loaded once by `scripts/seed-aggregates.py`, or by the first request on an empty
database, and is never read while answering a request. `tests/test_aggregates.py` compares the SQL view
against the old file-based computation for four filter combinations, and proves the API answers 503
rather than falling back to the file when there is no database.

## D-006 - The audit log is append-only
Every create writes a row with who, what, which record, when, IP and request id. The table refuses
UPDATE and DELETE by trigger, and the route that reads it needs an admin key, so an operator can read
the history and nobody can rewrite it. Plans and notes are shareable by their code and there are no
accounts, so an own-rows permission is not applicable here and the status page says so.

## Limits of the free tier
- In-process rate limiter: per instance, not global.
- No managed database backups: the restore drill is the evidence.
- Serverless cold starts are included in the p95, reported as measured.

## Deploy budget

The host allows one hundred deployments a day across the whole programme, and a deploy hook and
a git push spend the same allowance. That is why this repository deploys once per project per
day, from a push to `main` (production) or `staging` (staging), and only when the work is
batched. No deploy is spent to look at a setting or a route: a change is checked locally or it
shows up on the next real deploy.
