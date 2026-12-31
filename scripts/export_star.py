"""Export the dashboard's star schema from Postgres, as CSV a BI tool can load.

The dashboard's own facts are already in the database (app/aggregates.py loads the published cube
into them); this writes them out with the dimensions a Power BI model relates them to. Nothing here
is typed by hand: every row comes from the tables the dashboard itself reads.

    DATABASE_URL=... python scripts/export_star.py [out_dir]
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "star"

# Dimensions first, then the facts that point at them. Each dimension is written from what the
# facts reference, so the model never carries a key with no row behind it.
FILES: list[tuple[str, str]] = [
    ("dim_date", """
        SELECT month AS date_key,
               SUBSTRING(month, 1, 4)::int AS year,
               SUBSTRING(month, 6, 2)::int AS month_num
        FROM (SELECT month FROM olist_order_fact
              UNION SELECT month FROM olist_item_fact
              UNION SELECT month FROM olist_payment_fact) AS m
        ORDER BY 1
    """),
    ("dim_state", """
        SELECT state_key, state_key AS state
        FROM (SELECT DISTINCT state AS state_key FROM olist_order_fact
              UNION SELECT state FROM olist_item_fact
              UNION SELECT state FROM olist_payment_fact) AS s
        ORDER BY 1
    """),
    ("dim_category", """
        SELECT DISTINCT category FROM olist_item_fact ORDER BY 1
    """),
    ("fact_order", """
        SELECT month AS date_key, state, orders, payments, delivered, late,
               delivery_days_sum, reviews, review_sum
        FROM olist_order_fact ORDER BY month, state
    """),
    ("fact_item", """
        SELECT month AS date_key, state, category, revenue, freight, items, orders
        FROM olist_item_fact ORDER BY month, state, category
    """),
    ("fact_payment", """
        SELECT month AS date_key, state, payment_type, value, n
        FROM olist_payment_fact ORDER BY month, state, payment_type
    """),
]


def _cell(value):
    """A driver can hand back bytes on a database whose encoding it cannot read; CSV needs text."""
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value


def _connect():
    import psycopg
    from psycopg.rows import dict_row

    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10)


def export(out: Path, conn=None) -> dict:
    """Write every file above and return the row count written for each."""
    conn = conn or _connect()
    out.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for name, sql in FILES:
        rows = conn.execute(sql).fetchall()
        path = out / f"{name}.csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            if rows:
                writer.writerow(list(rows[0].keys()))
                for row in rows:
                    writer.writerow([_cell(row[k]) for k in rows[0].keys()])
        counts[name] = len(rows)
    return counts


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://")):
        print("DATABASE_URL is required: this exports the real database, not a sample", file=sys.stderr)
        return 2
    out = Path(argv[0]) if argv else DEFAULT_OUT
    counts = export(out)
    for name, n in counts.items():
        print(f"{name}: {n} rows")
    if not counts.get("fact_order"):
        print("no order facts: the export is only headers", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
