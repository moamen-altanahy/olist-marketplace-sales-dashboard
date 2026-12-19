# API reference — Olist marketplace sales

Base URL: https://olist-marketplace-sales.vercel.app. Answers are JSON unless a row says CSV. Every answer carries an `X-Request-Id`
header, and every error carries the same id in the body as `request_id`, so a report can be traced
to one request.

Errors: `400` for a bad request (the body says which field), `401` for a missing or wrong key,
`404` for an unknown route, `429` with `Retry-After` when a limit is hit, `503` when the database
does not answer.

## Pages

| Path | What it is |
|---|---|
| `/` | the app |
| `/status` | the status page: one row per item of the standard, with its evidence |
| `/demo` | the guided demo: every button sends a real request and prints the real answer |
| `/docs` | the interactive API documentation FastAPI generates from these routes |

## Endpoints

| Method | Path | What it returns | Notes |
|---|---|---|---|
| GET | `/api/health` | liveness and readiness: one check per dependency, `503` if one fails | |
| GET | `/api/ops/status` | the CI numbers from `status.json` and the live check | |
| GET | `/api/audit` | the newest audit rows: who, what, record, when, IP, request id | `X-Admin-Key`; `401` without it |
| GET | `/api/meta` | the month range, states and categories the cube covers |  |
| GET | `/api/overview` | the dashboard payload for a month range and state | `?section=` returns one part |
| GET | `/api/monthly.csv` | the monthly table as CSV |  |
| GET | `/api/states.csv` | the state table as CSV |  |
| GET | `/api/categories.csv` | the category table as CSV |  |
| GET | `/api/state-notes` | the notes on a state |  |
| POST | `/api/state-notes` | save a note | rate limited; the audit log records it |
| GET | `/api/errors/summary` | how many browser and server errors arrived in the last 24 h | |
| POST | `/api/errors` | store a browser error report | `400` without a message |

## Authentication

`X-Admin-Key` reads the audit log; with no key configured on the deployment the route answers `401`
rather than opening. The notes write route is open to a visitor and rate limited.

## Limits

Writes are limited per client with `429` and `Retry-After`.

## Data source

Every figure on the page comes from Postgres through SQL; there is no data file behind a request.
The dimensions are loaded once per process and reused.
