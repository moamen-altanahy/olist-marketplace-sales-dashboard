"""Audit log: every create writes one row, and the table refuses to be rewritten.

Who did it, what they did, which record, when, from where and with which request id.
The table is append-only by trigger, so no request can edit or delete a row, and the
route that reads it needs the admin key (ADMIN_KEY) instead of being open.
"""
import hmac
import os
import time

from . import hardening

TABLE = "audit_log"

DDL = (
    """CREATE TABLE IF NOT EXISTS audit_log (
        id BIGSERIAL PRIMARY KEY,
        at TIMESTAMPTZ NOT NULL DEFAULT now(),
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        entity TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        ip TEXT,
        request_id TEXT,
        detail JSONB)""",
    "CREATE INDEX IF NOT EXISTS audit_log_at_idx ON audit_log (at DESC)",
    """CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
     BEGIN RAISE EXCEPTION 'audit_log is append-only'; END;
     $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log",
    """CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log
       FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()""",
)

_ready = False


def enabled():
    return os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://"))


def _connect():
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10)


def _retry(fn, attempts=3):
    import psycopg
    last = None
    for i in range(attempts):
        try:
            return fn()
        except psycopg.OperationalError as exc:
            last = exc
            time.sleep(0.7 * (i + 1))
    raise last


def init():
    global _ready
    if _ready:
        return

    def run():
        con = _connect()
        try:
            for stmt in DDL:
                con.execute(stmt)
            con.commit()
        finally:
            con.close()

    _retry(run)
    _ready = True


def is_admin(request):
    """The admin key is compared in constant time; with no key configured the route stays closed."""
    key = os.environ.get("ADMIN_KEY", "")
    if not key:
        return False
    got = request.headers.get("x-admin-key", "")
    return hmac.compare_digest(got, key)


def record(request, action, entity, entity_id, detail=None):
    """One row per change. A failure here is logged and never breaks the write it describes."""
    from . import observability as obs

    rid = getattr(request.state, "request_id", "") or request.headers.get("x-request-id", "")
    try:
        init()

        def run():
            con = _connect()
            try:
                import json
                con.execute(
                    "INSERT INTO audit_log (actor, action, entity, entity_id, ip, request_id, detail) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb)",
                    ("visitor", action, entity, str(entity_id), hardening.client_key(request), rid,
                     json.dumps(detail) if detail else None))
                con.commit()
            finally:
                con.close()

        _retry(run)
    except Exception as exc:  # noqa: BLE001
        obs.log("error", "audit_write_failed", requestId=rid, action=action, entity=entity, error=str(exc)[:200])


def entries(limit=50):
    init()

    def run():
        con = _connect()
        try:
            with con.cursor() as cur:
                cur.execute("SELECT at, actor, action, entity, entity_id, ip, request_id, detail "
                            "FROM audit_log ORDER BY at DESC LIMIT %s", (limit,))
                return cur.fetchall()
        finally:
            con.close()

    return _retry(run)

def summary():
    """Public and redacted: how many writes are recorded, and the last one.

    No actor and no IP here - those stay behind the admin key on /api/audit. This exists so anyone
    can see that every write is recorded, which is the part the standard asks to be visible.
    """
    init()

    def run():
        con = _connect()
        try:
            with con.cursor() as cur:
                # the connection hands back dict rows, so read them by name
                cur.execute("SELECT count(*) AS n FROM audit_log")
                total = cur.fetchone()["n"]
                cur.execute("SELECT at, action, entity, entity_id, request_id FROM audit_log "
                            "ORDER BY at DESC LIMIT 1")
                row = cur.fetchone()
            return total, row
        finally:
            con.close()

    total, row = _retry(run)
    last = None
    if row:
        at = row.get("at")
        last = {
            "at": at.isoformat() if hasattr(at, "isoformat") else str(at),
            "action": row.get("action"), "entity": row.get("entity"),
            "entity_id": row.get("entity_id"), "request_id": row.get("request_id"),
        }
    return {"entries": int(total), "last": last,
            "note": "the full log, with the actor and the IP, is admin-key only at /api/audit"}
