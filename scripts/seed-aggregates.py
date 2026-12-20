#!/usr/bin/env python3
"""Load the published pipeline artifact into the dashboard tables.

The app never reads data/summary.json while answering a request; this script is
how those rows get into Postgres in the first place.  It replaces the contents
of the aggregate tables, so it is safe to run on every deploy.

    DATABASE_URL=postgres://... python scripts/seed-aggregates.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import aggregates  # noqa: E402
from app import limits  # noqa: E402


def main():
    if not aggregates.enabled():
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    counts = aggregates.seed()
    if not isinstance(counts, dict):
        print("the seed did not report counts; refusing to say it worked", file=sys.stderr)
        return 1
    limits_count = limits.seed()
    for table, n in counts.items():
        print("SEED table=%s rows=%d" % (table, n))
    print("SEED table=company_limits rows=%d" % limits_count)
    print("SEED OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
