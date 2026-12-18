# Staging

Staging is a second deployment of this same code, on its own Vercel project, fed by the `staging`
branch, with its own database. It is not a preview deployment: previews on the free plan answer 302 to
Vercel Authentication, so a stranger cannot open one.

## What is different from production

| Thing | Production | Staging |
| --- | --- | --- |
| branch | `main` | `staging` |
| Vercel project | the main project | the project whose id is in `VERCEL_PROJECT_ID_STAGING` |
| database | production database | its own database, seeded from scratch |
| data | real visitor notes | test data only |

## How a staging deploy happens

1. `main` is merged into `staging` so the branch is level with production code.
2. The push to `staging` triggers CI, which runs the same suite against a throwaway database.
3. The deploy job deploys that branch to the staging project.
4. The staging database is seeded once: `npm run db:init` equivalent here is
   `python scripts/seed-aggregates.py` for the facts plus the note table the app creates itself.

## Verifying it by hand

```bash
curl -s "$STAGING_URL/api/health" | jq .          # ok true, db ok true, the commit it serves
curl -s -o /dev/null -w '%{http_code}\n' "$STAGING_URL/status"   # 200 without a login
curl -s -o /dev/null -w '%{http_code}\n' "$STAGING_URL/demo"     # 200 without a login
curl -s "$STAGING_URL/api/overview" | jq .kpi.orders             # real rows, not zeros
```
