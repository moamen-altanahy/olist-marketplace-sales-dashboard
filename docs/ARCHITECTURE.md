# Architecture — Olist marketplace sales dashboard

**What it is.** A sales dashboard over 98,207 real orders from the Olist Brazilian marketplace (2017-01 to
2018-08). Inside the window: item revenue R$13,449,529.68, freight R$2,234,177.06, payments R$15,687,157.17, an
average order of R$137, 8.1% of deliveries late and 12.5 days average delivery. Four views — overview, states,
delivery and payments — each recomputed from the filtered slice.

**Live.** https://moamen-altanahy.github.io/olist-marketplace-sales-dashboard/ ·
**Code.** https://github.com/moamen-altanahy/olist-marketplace-sales-dashboard

## Components

| Layer | Technology | Why |
| --- | --- | --- |
| Pipeline | `pipeline.py` (pandas) | joins the six published CSVs, applies the cleaning rules and writes the cube |
| Dataset artifact | `data/cube.json` (and a copy under `docs/data/`) | the dashboard is static and reads one file |
| API | FastAPI (`app/main.py`, `app/aggregates.py`, `app/state_notes.py`, `app/audit.py`, `app/hardening.py`, `app/observability.py`, `app/status_page.py`) | the same numbers over HTTP plus per-state notes |
| Writable state | Postgres when `DATABASE_URL` is set; SQLite in tests | notes and audit rows need a durable store |
| Frontend | static page under `docs/` (Arabic/English) | one deploy on GitHub Pages, no build step |
| Hosting | GitHub Pages for the page, a Python runtime for `api/index.py` | the dashboard is the product |

## Cleaning rules, all counted

```
99,441 raw orders
  - 1,234 cancelled or unavailable (no delivered value)
  -   297 outside 2017-01 .. 2018-08
= 98,207 kept, 97,910 inside the window
item revenue = sum of price        freight kept separate, never mixed in
payments     = checked against the payments CSV (R$15,687,157.17), not forced to equal revenue + freight
```

Payments are not reconciled to item revenue plus freight on purpose: vouchers and instalment rows are recorded at
order level, so forcing equality would mean inventing an allocation.

## Data model

The dataset is a pipeline artifact (`data/cube.json`), not a table. Writable state lives in Postgres when
`DATABASE_URL` is set:

| Table | Carries |
| --- | --- |
| `state_notes` | a note against a state, with author and request id |
| `audit_log` | who wrote a note, with the request id |

Invariants: kept orders plus dropped orders equal the raw count; late deliveries never exceed delivered orders; the
payment total in the cube equals the payments CSV total.

## Routes

- `GET /` the app, `GET /api/health`, `GET /api/meta`, `GET /api/overview`, `GET /api/ops/status`, `GET /status`
- `GET /api/states.csv`, `GET /api/categories.csv`, `GET /api/monthly.csv`

## Where the numbers on the status page come from

CI runs the pipeline tests (which skip the raw-CSV checks when the source files are absent and always run the
invariants), the API tests with coverage, the end-to-end script and the load test (200 requests), then writes
`status.json`, which `app/status_page.py` renders. The committed run records 53 tests passed, 0 failed and a p95 of
34.4 ms over 200 requests with 0 errors.

## Known limits

- The raw CSVs are not in the repo (they are Kaggle downloads), so the source-level tests skip themselves when the
  files are absent; the invariants always run.
- No database restore drill recorded for the dataset artifact.
- No staging deployment with its own database.
