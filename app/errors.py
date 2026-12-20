"""A small error sink: the browser and the server report an error, and the status page's
monitoring row counts what arrived in the last day. The table is created on first use, so a
fresh database needs no migration."""
from __future__ import annotations

import os

import psycopg

TABLE = """
create table if not exists error_events (
  id bigserial primary key,
  ts timestamptz not null default now(),
  message text not null,
  stack text,
  url text,
  user_agent text,
  request_id text
)
"""


def enabled() -> bool:
    return bool(os.environ.get("DATABASE_URL"))


def _connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def init() -> None:
    with _connect() as conn:
        conn.execute(TABLE)


def record(message, stack=None, url=None, user_agent=None, request_id=None) -> None:
    init()
    with _connect() as conn:
        conn.execute(
            "insert into error_events (message, stack, url, user_agent, request_id) values (%s,%s,%s,%s,%s)",
            (str(message)[:4000], str(stack or "")[:4000], str(url or "")[:500],
             str(user_agent or "")[:500], str(request_id or "")[:128]),
        )


def count_24h() -> int:
    init()
    with _connect() as conn:
        row = conn.execute("select count(*) from error_events where ts > now() - interval '24 hours'").fetchone()
    return int(row[0]) if row else 0
