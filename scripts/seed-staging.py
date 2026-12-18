#!/usr/bin/env python3
"""Create the schema and load the data a staging database needs, in one command.

    DATABASE_URL=postgres://... python scripts/seed-staging.py

It is safe to run twice: the fact tables are replaced from the published cube and the
note and audit tables are only created if they are missing.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import aggregates, audit, state_notes  # noqa: E402


def main():
    if not aggregates.enabled():
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2

    state_notes.init()
    audit.init()
    counts = aggregates.seed()

    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        for table in ("olist_order_fact", "olist_item_fact", "olist_payment_fact",
                      "olist_dimension", "olist_state_notes", "audit_log"):
            n = con.execute("select count(*)::int from " + table).fetchone()[0]
            print("%-22s %6d rows" % (table, n))

    print("seeded: %d order rows, %d item rows, %d payment rows from the published cube"
          % (counts["orders"], counts["items"], counts["payments"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
