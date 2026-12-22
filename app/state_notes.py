"""Notes on a state, saved in Postgres: a visitor pins an observation about one state's orders."""
import os
import time

NOTE_MAX = 300
ROW_CAP = 800
TABLE = "olist_state_notes"

_ready = False


def _connect():
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10)


def _retry(fn, attempts=3):
    """The database sleeps when idle; retry the first cold connection instead of failing the request."""
    import psycopg
    last = None
    for i in range(attempts):
        try:
            return fn()
        except psycopg.OperationalError as exc:
            last = exc
            time.sleep(0.7 * (i + 1))
    raise last


def enabled():
    return os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://"))


def init():
    global _ready
    if _ready:
        return

    def run():
        con = _connect()
        try:
            con.execute("CREATE TABLE IF NOT EXISTS " + TABLE + """ (
                id BIGSERIAL PRIMARY KEY,
                state TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
            # moderation without destroying the record: a hidden note stays in the table and in the
            # audit trail, and stops being listed.
            con.execute("ALTER TABLE " + TABLE + " ADD COLUMN IF NOT EXISTS hidden BOOLEAN NOT NULL DEFAULT false")
            con.commit()
        finally:
            con.close()

    _retry(run)
    _ready = True


def list_notes(limit=100):
    init()

    def run():
        con = _connect()
        try:
            rows = con.execute("SELECT id, state, body, created_at FROM " + TABLE +
                               " WHERE hidden = false ORDER BY id DESC LIMIT " + str(int(limit))).fetchall()
            for r in rows:
                r["created_at"] = r["created_at"].isoformat()
            return rows
        finally:
            con.close()

    return _retry(run)


def add_note(state, body):
    init()

    def run():
        con = _connect()
        try:
            n = con.execute("SELECT count(*) AS n FROM " + TABLE).fetchone()["n"]
            if n >= ROW_CAP:
                return None
            row = con.execute("INSERT INTO " + TABLE + " (state, body) VALUES (%s, %s) RETURNING id, state, body, created_at",
                              (state, body)).fetchone()
            con.commit()
            row["created_at"] = row["created_at"].isoformat()
            return row
        finally:
            con.close()

    return _retry(run)


def set_hidden(note_id, hidden=True):
    """Moderation: hide or restore a note. The row and its audit trail stay."""
    init()

    def run():
        con = _connect()
        try:
            row = con.execute("UPDATE " + TABLE + " SET hidden = %s WHERE id = %s RETURNING id, hidden",
                              (bool(hidden), int(note_id))).fetchone()
            con.commit()
            return row
        finally:
            con.close()

    return _retry(run)


def delete(note_id):
    """Remove a note outright. The audit log keeps the record of the delete."""
    init()

    def run():
        con = _connect()
        try:
            row = con.execute("DELETE FROM " + TABLE + " WHERE id = %s RETURNING id", (int(note_id),)).fetchone()
            con.commit()
            return row
        finally:
            con.close()

    return _retry(run)


def recent_bodies(limit=200):
    """The last few bodies, for the duplicate guard: the same text twice is spam, not a note."""
    init()

    def run():
        con = _connect()
        try:
            rows = con.execute("SELECT body FROM " + TABLE + " ORDER BY id DESC LIMIT %s", (int(limit),)).fetchall()
            return [r["body"] for r in rows]
        finally:
            con.close()

    return _retry(run)
