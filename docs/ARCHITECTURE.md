# Architecture

**What it is.** Olist Marketplace Sales Dashboard (تحليل مبيعات سوق أوليست). A FastAPI service answers
the sales questions and serves the page; PostgreSQL holds the marketplace facts, the visitor notes and
the audit log, and every figure on the page is a SQL query.

**Live.** set by `LIVE_URL` on the host · **Health.** `/api/health` · **Status.** `/status`

## Components

| Layer | Technology | Why |
| --- | --- | --- |
| API | FastAPI on the Python runtime, one entry point `api/index.py` | typed routes, OpenAPI for free |
| Database | PostgreSQL via psycopg (`DATABASE_URL`) | the facts, the notes and the audit log, with real constraints |
| Frontend | one HTML page served by the app | no build step to break |
| Hosting | Vercel | free tier, deploys from this repository |
| CI | GitHub Actions with a `postgres:16` service | the suite runs against a real database |

## Request path

1. The browser calls the API.
2. `hardening.Hardening` gives the request an id, sets the security headers and writes one JSON log
   line with the same id.
3. Writes pass the per-address limiter before touching the database, and a create writes an audit row.
4. `/api/health` checks the database on every call; `/status` renders the numbers CI wrote.

## Data model

The dashboard's facts are three tables, loaded once from the published cube by
`scripts/seed-aggregates.py` (or by the first request on an empty database):

| Table | Grain | Rows |
| --- | --- | --- |
| `olist_order_fact` | month × state | 533 |
| `olist_item_fact` | month × state × category | 11,657 |
| `olist_payment_fact` | month × state × payment type | 1,612 |

`olist_dimension` holds the months, states, categories and payment types in the order the cube
published them; `olist_meta` holds the raw row counts and the category translation.

`olist_state_notes` is what visitors add, and `audit_log` records every create: who, what, which
record, when, from where and with which request id. `audit_log` refuses UPDATE and DELETE by trigger.

## Where the numbers on the status page come from

| Number | Source |
| --- | --- |
| test count | `pytest --junitxml`, parsed by `scripts/status-report.py` |
| coverage | `coverage json` |
| last CI run | `GITHUB_RUN_ID`, `GITHUB_SHA` and the run URL in `status.json` |
| response time | the load test p95 plus the live database check timing |
| security | the end-to-end run's `SECURITY:` line |
| backup | the restore drill's own `ok: true` |

## Known limits

- The rate limiter is in-process: per instance, not global.
- No managed backups on the free tier: the restore drill in CI is the backup story.
- The facts are a monthly cube. Day-level questions are out of scope by construction, not by accident.
