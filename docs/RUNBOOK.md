# Runbook

## Check the service

```bash
curl -s "$LIVE_URL/api/health" | jq .
curl -s "$LIVE_URL/api/ops/status" | jq .live
curl -s "$LIVE_URL/status" | head -20
```

## Run it locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest httpx coverage
export DATABASE_URL=postgres://user:pass@host:5432/db
export ADMIN_KEY=local-admin-key
uvicorn api.index:app --reload --port 8000
```

The first request fills the fact tables from `data/cube.json` if they are empty; to do it explicitly:

```bash
python scripts/seed-aggregates.py
```

## Run the tests the way CI does

```bash
coverage run -m pytest -q --junitxml=junit.xml && coverage json -o coverage.json
python tests/e2e.py http://127.0.0.1:8000
node scripts/load-test.mjs
DRILL_TABLES=olist_state_notes,olist_order_fact,olist_item_fact,audit_log python scripts/backup-restore-drill.py
python scripts/status-report.py --coverage coverage.json --junit junit.xml --load load-results.json \
  --e2e e2e.log --drill drill.json --out status.json
```

## When something is wrong

| Symptom | First check | Then |
| --- | --- | --- |
| `/api/health` 503 | `checks.db.error` | is `DATABASE_URL` set? is the database awake? |
| a page answers 500 with a request id | the log line with that id | the traceback is in the same line |
| the tables are empty | `select count(*) from olist_order_fact` | run `scripts/seed-aggregates.py` |
| status page shows old numbers | the last run on `main` | did the `[skip ci]` status commit land? |
| slow responses | the load test p95 | cold start, or a query without an index |

## Access and secrets

`DATABASE_URL` and `ADMIN_KEY` live in the host environment and in the CI service container only.
