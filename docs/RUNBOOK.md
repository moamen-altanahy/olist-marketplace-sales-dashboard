# Runbook — Olist marketplace sales dashboard

## 1. Check the service

```bash
curl -s <api>/api/health | jq .
curl -s <api>/api/meta | jq .
```

The dashboard is static; `/api/meta` returns the order counts the cube holds, which is the quickest check that the
pipeline output matches the page.

## 2. Rebuild the cube

```bash
# download the six Olist CSVs into ./olist/ (links in the README)
python3 pipeline.py                 # writes data/cube.json and docs/data/cube.json
python3 -m http.server 8000 --directory docs
```

## 3. Environment

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | Postgres for state notes and the audit log; unset means those routes refuse |
| `APP_VERSION` | reported on `/api/health` |
| `RATE_LIMIT` | request budget |

## 4. Tests, the way CI runs them

```bash
python3 -m unittest tests.test_olist -v     # source tests (skip without ./olist/) plus the invariants
pytest -q                                   # API and aggregate tests
python tests/e2e.py                         # end-to-end against a running app
node scripts/load-test.mjs                  # 200 requests
python status_report.py                     # writes status.json
```

## 5. Deploy

The page publishes from `docs/` to GitHub Pages; the API deploys `api/index.py`. Re-run `pipeline.py` before a deploy
that changes the data.

## 6. Rollback

Revert the commit and push; Pages republishes and the API redeploys. The cube is in the repo, so the numbers roll back
with the code.

## 7. When something looks wrong

1. `GET /api/meta` — the order count; if it is zero the cube is missing from the build.
2. Compare a state's revenue with the cube: page and API read the same file, so a difference means one is stale.
3. If a note is missing, check `DATABASE_URL`.
4. Check whether the source-level tests ran or skipped: a skipped run proves less.

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| Order count lower than expected | the window or the status filter changed | check the cleaning rules in the README |
| Payments do not equal revenue plus freight | by design: vouchers and instalments are order-level | read `docs/DECISIONS.md` D-001 |
| Source tests skipped | `./olist/` is absent | download the CSVs and re-run locally |
| Note save fails | `DATABASE_URL` unset | set it on the host |
