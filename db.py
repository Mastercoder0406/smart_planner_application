"""db.py - ONE database API for the whole project.

* DATABASE_URL not set  -> local SQLite file (database.db). Your laptop workflow and tests are unchanged.
* DATABASE_URL set      -> PostgreSQL (Neon, Supabase, Render Postgres...). Used in production.

The rest of the code keeps writing SQLite-style SQL ("?" placeholders, cursor.lastrowid, PRAGMA table_info, rowid,
strftime(..., 'unixepoch')). For PostgreSQL this module translates those few constructs on the fly, so app.py and
obstacle_store.py need no per-database branches."""
import os
import re
import sqlite3
import threading
import time

_PG_ERRORS = ()
try:
    import psycopg2
    import psycopg2.extensions
    import psycopg2.extras
    import psycopg2.pool
    _PG_ERRORS = (psycopg2.Error,)
    # AVG()/SUM() come back as Decimal in PostgreSQL; JSON and the charts expect plain numbers.
    psycopg2.extensions.register_type(psycopg2.extensions.new_type(
        psycopg2.extensions.DECIMAL.values, "DEC2FLOAT", lambda v, cur: float(v) if v is not None else None))
except ImportError:                                   # SQLite-only machines don't need psycopg2
    psycopg2 = None


def database_url():
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):                 # some hosts still hand out the old scheme
        url = "postgresql://" + url[len("postgres://"):]
    return url


def is_postgres():
    return database_url().startswith("postgresql://")


# ── SQL translation (SQLite dialect -> PostgreSQL) ────────────────────────────────
_TS_COLS = r"(created_at|updated_at|reported_at|collected_at|resolved_at)"


def to_pg(sql, has_params):
    """Returns (translated_sql, wants_lastrowid)."""
    s = sql.strip().rstrip(";")
    m = re.match(r"PRAGMA\s+table_info\((\w+)\)", s, re.I)
    if m:                                             # same shape as SQLite: row[1] is the column name
        return ("SELECT ordinal_position - 1, column_name, data_type, 0, NULL, 0 FROM information_schema.columns "
                f"WHERE table_schema = current_schema() AND table_name = '{m.group(1)}' ORDER BY ordinal_position"), False
    if re.match(r"CREATE\s+TABLE", s, re.I):
        s = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "SERIAL PRIMARY KEY", s, flags=re.I)
        s = re.sub(r"\bREAL\b", "DOUBLE PRECISION", s, flags=re.I)           # REAL is only 32-bit in PostgreSQL: blurs GPS
        s = re.sub(_TS_COLS + r"\s+INTEGER", r"\1 BIGINT", s, flags=re.I)    # unix seconds: BIGINT, no 2038 problem
    s = re.sub(r"ADD\s+COLUMN\s+(?!IF\s+NOT\s+EXISTS)", "ADD COLUMN IF NOT EXISTS ", s, flags=re.I)
    s = re.sub(r"\browid\b", "id", s, flags=re.I)
    s = re.sub(r"strftime\(\s*'%Y-%m-%d'\s*,\s*(\w+)\s*,\s*'unixepoch'\s*\)", r"to_char(to_timestamp(\1), 'YYYY-MM-DD')", s, flags=re.I)
    wants_id = bool(re.match(r"INSERT\s+INTO", s, re.I)) and "RETURNING" not in s.upper()
    if wants_id:
        s += " RETURNING id"
    if has_params:
        s = s.replace("%", "%%").replace("?", "%s")
    return s, wants_id


# ── connection pool for PostgreSQL ────────────────────────────────────────────────
_pool, _pool_lock = None, threading.Lock()


def _get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = psycopg2.pool.ThreadedConnectionPool(
                0, int(os.getenv("DB_POOL_MAX", "10")), database_url(), connect_timeout=15,
                keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3)
        return _pool


def _checkout(retries=3):
    """A live connection. Neon scales to zero when idle and drops old connections: ping, and retry with a fresh one."""
    pool, last = _get_pool(), None
    for attempt in range(retries):
        raw = None
        try:
            raw = pool.getconn()
            with raw.cursor() as c:
                c.execute("SELECT 1")
            raw.rollback()
            return raw
        except _PG_ERRORS as e:
            last = e
            if raw is not None:
                pool.putconn(raw, close=True)
            time.sleep(0.4 * (attempt + 1))
    raise last


# ── wrappers: same surface as sqlite3 connection/cursor ───────────────────────────
class Cur:
    def __init__(self, conn):
        self._conn = conn
        self._pg = conn._pg
        if self._pg:
            fac = psycopg2.extras.DictCursor if conn.row_factory else None   # DictRow: row[0] and row["name"] both work
            self._c = conn._raw.cursor(cursor_factory=fac)
        else:
            self._c = conn._raw.cursor()
        self.lastrowid = None

    def execute(self, sql, params=()):
        if self._pg:
            q, wants_id = to_pg(sql, bool(params))
            self._c.execute(q, tuple(params) if params else None)
            if wants_id:
                row = self._c.fetchone()
                self.lastrowid = row[0] if row else None
        else:
            self._c.execute(sql, params)
            self.lastrowid = self._c.lastrowid
        return self

    def executemany(self, sql, seq):
        for p in seq:
            self.execute(sql, p)
        return self

    def fetchone(self): return self._c.fetchone()
    def fetchall(self): return self._c.fetchall()
    def fetchmany(self, n=None): return self._c.fetchmany(n) if n else self._c.fetchmany()
    def close(self): self._c.close()
    def __iter__(self): return iter(self._c)
    rowcount = property(lambda self: self._c.rowcount)
    description = property(lambda self: self._c.description)


class Conn:
    def __init__(self, raw, pg):
        self._raw, self._pg, self._rf, self._closed = raw, pg, None, False

    @property
    def row_factory(self): return self._rf

    @row_factory.setter
    def row_factory(self, value):                     # keep sqlite3.Row / DictRow behaviour for code that sets it
        self._rf = value
        if not self._pg:
            self._raw.row_factory = value

    def cursor(self): return Cur(self)
    def execute(self, sql, params=()): return self.cursor().execute(sql, params)
    def executemany(self, sql, seq): return self.cursor().executemany(sql, seq)
    def commit(self): self._raw.commit()
    def rollback(self): self._raw.rollback()

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._pg:
            try:
                self._raw.rollback()                  # never hand back a connection with an open transaction
            except _PG_ERRORS:
                pass
            _get_pool().putconn(self._raw, close=bool(getattr(self._raw, "closed", 0)))
        else:
            self._raw.close()

    def __enter__(self): return self

    def __exit__(self, exc_type, exc, tb):
        self.rollback() if exc_type else self.commit()
        return False


def connect():
    if is_postgres():
        if psycopg2 is None:
            raise RuntimeError("DATABASE_URL is set but psycopg2 is not installed (pip install psycopg2-binary)")
        return Conn(_checkout(), True)
    return Conn(sqlite3.connect(os.getenv("SQLITE_PATH", "database.db")), False)


def check():
    """For /health/db: proves the database answers (and wakes a sleeping Neon compute)."""
    conn = connect()
    try:
        conn.execute("SELECT 1").fetchone()
        return True
    finally:
        conn.close()
