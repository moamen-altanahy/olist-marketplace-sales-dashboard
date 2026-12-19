"""The limits this app enforces, kept in the database so a visitor can read them and try them.

The same numbers are enforced in code; this table is the published copy, seeded by
scripts/seed-aggregates.py, and /api/limits answers from it. When the table is not there yet the
endpoint falls back to the constants below and says so, so the answer never invents a limit.
"""
from __future__ import annotations

import os

import psycopg

TABLE = """
create table if not exists company_limits (
  key text primary key,
  value numeric not null,
  note_ar text,
  note_en text
)
"""

# key, value, note_ar, note_en
DEFAULTS = [
    ("min_note_length", 3, "\u0623\u0642\u0644 \u0637\u0648\u0644 \u0644\u0644\u0645\u0644\u0627\u062d\u0638\u0629", "shortest note accepted"),
    ("max_note_length", 300, "\u0623\u0642\u0635\u0649 \u0637\u0648\u0644 \u0644\u0644\u0645\u0644\u0627\u062d\u0638\u0629", "longest note accepted"),
    ("notes_per_10_min", 10, "\u0623\u0642\u0635\u0649 \u0639\u062f\u062f \u0645\u0644\u0627\u062d\u0638\u0627\u062a \u0643\u0644 \u0661\u0660 \u062f\u0642\u0627\u0626\u0642", "notes per 10 minutes"),
]


def enabled() -> bool:
    return bool(os.environ.get("DATABASE_URL"))


def _connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def seed() -> int:
    """Write the limits, idempotently, and return how many rows the table holds."""
    init()
    with _connect() as con:
        for key, value, note_ar, note_en in DEFAULTS:
            con.execute(
                "insert into company_limits (key, value, note_ar, note_en) values (%s,%s,%s,%s) "
                "on conflict (key) do update set value = excluded.value, note_ar = excluded.note_ar, note_en = excluded.note_en",
                (key, value, note_ar, note_en),
            )
        row = con.execute("select count(*) from company_limits").fetchone()
    return int(row[0]) if row else 0


def init() -> None:
    with _connect() as con:
        con.execute(TABLE)


def all() -> dict:
    """The limits, from the database when it has them, from the constants otherwise."""
    if enabled():
        try:
            init()
            with _connect() as con:
                rows = con.execute("select key, value, note_ar, note_en from company_limits order by key").fetchall()
            if rows:
                return {"source": "database", "limits": [
                    {"key": r[0], "value": float(r[1]), "note_ar": r[2], "note_en": r[3]} for r in rows]}
        except Exception:  # noqa: BLE001 - the fallback below is the answer, and it says so
            pass
    return {"source": "configuration", "limits": [
        {"key": k, "value": v, "note_ar": a, "note_en": e} for k, v, a, e in DEFAULTS]}
