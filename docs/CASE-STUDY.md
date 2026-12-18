# Case study: Olist Marketplace Sales Dashboard

**What it is.** A sales dashboard over the Olist Brazilian marketplace dataset: where the revenue
comes from, which states carry it, which categories move, how late the deliveries are, and what
customers pay with. Every number is a query against a real database.

## The problem

Marketplace sales questions usually arrive as a spreadsheet screenshot: no filters, no reproducible
steps, and no way to tell which numbers were computed before or after the cleaning step. A dashboard
that reads a JSON file is the same problem with a nicer frame: the page and the data can disagree and
nobody notices.

## What was built

- A pipeline (`pipeline.py`) that cleans the raw dataset once and writes the published cube.
- Three fact tables in PostgreSQL (month × state orders, month × state × category items, month × state
  × payment type payments) loaded from that cube, and a FastAPI service whose every figure is a SQL
  aggregate over them.
- Visitor notes against a state, stored in the database, each one writing an audit row.
- A nine-section status page rendered by the service, and a guided demo inside the app.

## The hard parts, and what was done about them

1. **A page fed by a file.** The aggregates were computed in Python from `data/cube.json` on every
   request. They now come from SQL over the fact tables, and a test reimplements the old computation
   from the file and compares the two for four filter combinations, field by field.
2. **Filters that silently widened.** An unknown state used to fall back to "all"; it now answers 400
   with the list of valid states.
3. **A health check that could not fail.** It now checks the database and reports the row count it
   read, which is what makes the status page worth reading.
4. **An audit write that failed silently.** The first version called a helper this app does not have;
   the error was logged and swallowed. The end-to-end suite now fails when the row is missing.

## Results, measured

Every number is written by this project's own pipeline and shown on its status page: test count,
coverage, the p95 of the load test, the restore drill's table comparison, and the live database check
timing. None of them is typed into this document.

## What is deliberately not there

No managed backups, an in-process rate limiter, and cold starts on the serverless host. Each is in
`docs/DECISIONS.md` under "Limits of the free tier".
