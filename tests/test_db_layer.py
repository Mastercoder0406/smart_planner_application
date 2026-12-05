"""Same assertions on SQLite (always) and PostgreSQL (when TEST_DATABASE_URL is set), so the two can't drift apart."""
import os, sqlite3, time
import pytest
import db, obstacle_store

USERS = """CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  is_admin INTEGER DEFAULT 0, max_slope REAL DEFAULT 6.0, comfort_weight REAL DEFAULT 0.5, disliked_surfaces TEXT DEFAULT '[]',
  route_type TEXT DEFAULT 'balanced', created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);"""
OBST = """CREATE TABLE IF NOT EXISTS obstacles (
  id INTEGER PRIMARY KEY AUTOINCREMENT, lat REAL NOT NULL, lng REAL NOT NULL, reported_at INTEGER NOT NULL, description TEXT);"""
HIST = """CREATE TABLE IF NOT EXISTS route_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, start_lat REAL NOT NULL, start_lng REAL NOT NULL, end_lat REAL NOT NULL,
  end_lng REAL NOT NULL, route_length REAL, route_time REAL, weather_condition TEXT, created_at INTEGER NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users (id));"""

PG = os.getenv("TEST_DATABASE_URL")


@pytest.fixture(params=["sqlite"] + (["postgres"] if PG else []))
def conn(request, tmp_path, monkeypatch):
    if request.param == "sqlite":
        monkeypatch.delenv("DATABASE_URL", raising=False); monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "t.db"))
    else:
        monkeypatch.setenv("DATABASE_URL", PG)
        c = db.connect(); c.execute("DROP SCHEMA public CASCADE"); c.execute("CREATE SCHEMA public"); c.commit(); c.close()
    c = db.connect()
    for ddl in (USERS, OBST, HIST): c.execute(ddl)          # users first: PostgreSQL checks the foreign key at creation
    c.commit()
    yield c
    c.close()


def test_insert_returns_id_and_lookup_by_key_and_index(conn):
    now = int(time.time())
    cur = conn.execute("INSERT INTO users (name, email, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                       ("Atharva", "a@b.com", "h", now, now)); conn.commit()
    assert isinstance(cur.lastrowid, int) and cur.lastrowid >= 1
    conn.row_factory = sqlite3.Row                           # what app.py does
    row = conn.execute("SELECT * FROM users WHERE email = ?", ("a@b.com",)).fetchone()
    assert row["name"] == "Atharva" and row[1] == "Atharva" and row["max_slope"] == 6.0


def test_unique_email_is_enforced_and_connection_stays_usable(conn):
    now = int(time.time()); sql = "INSERT INTO users (name,email,password_hash,created_at,updated_at) VALUES (?,?,?,?,?)"
    conn.execute(sql, ("A", "dup@x.com", "h", now, now)); conn.commit()
    with pytest.raises(Exception):
        conn.execute(sql, ("B", "dup@x.com", "h", now, now))
    conn.rollback()
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1       # not stuck in an aborted transaction


def test_coordinates_keep_full_precision(conn):
    conn.execute("INSERT INTO obstacles (lat, lng, reported_at, description) VALUES (?,?,?,?)", (18.94001234567, 72.83456789012, 1, "x")); conn.commit()
    lat, lng = conn.execute("SELECT lat, lng FROM obstacles").fetchone()
    assert lat == 18.94001234567 and lng == 72.83456789012                       # REAL would round to ~7 digits in PostgreSQL


def test_obstacle_store_full_lifecycle(conn):
    obstacle_store.ensure_obstacle_columns(conn); obstacle_store.ensure_obstacle_columns(conn)   # idempotent
    now = int(time.time())
    oid = obstacle_store.add_obstacle(conn, 18.94, 72.83, "steps, no ramp", "stairs", now=now)
    assert [tuple(r) for r in obstacle_store.active_obstacles(conn, now=now)] == [(18.94, 72.83)]
    listed = obstacle_store.list_active_obstacles(conn, now=now)
    assert listed[0]["id"] == oid and listed[0]["obstacle_type"] == "stairs"
    assert obstacle_store.resolve_obstacle(conn, oid, now=now) is True
    assert obstacle_store.resolve_obstacle(conn, oid, now=now) is False                          # already resolved
    assert obstacle_store.active_obstacles(conn, now=now) == []


def test_dashboard_queries_and_numbers_are_plain_floats(conn):
    base = 1_790_000_000                                     # fixed unix day so the grouping is deterministic
    for i, ts in enumerate((base, base + 60, base + 90_000)):
        conn.execute("INSERT INTO route_history (start_lat,start_lng,end_lat,end_lng,route_length,route_time,created_at) VALUES (?,?,?,?,?,?,?)",
                     (1, 2, 3, 4, 100.0 + i, 5.0, ts))
    conn.commit()
    n, avg_len, avg_t = conn.execute("SELECT COUNT(*), COALESCE(AVG(route_length), 0), COALESCE(AVG(route_time), 0) FROM route_history").fetchone()
    assert n == 3 and isinstance(avg_len, float) and avg_len == 101.0 and avg_t == 5.0
    rows = conn.execute("""SELECT strftime('%Y-%m-%d', created_at, 'unixepoch') as date, COUNT(*) as count
                           FROM route_history WHERE created_at > ? GROUP BY date ORDER BY date ASC""", (base - 1,)).fetchall()
    assert [r[1] for r in rows] == [2, 1] and len(rows[0][0]) == 10


def test_percent_sign_in_sql_and_params(conn):
    now = int(time.time())
    conn.execute("INSERT INTO users (name,email,password_hash,created_at,updated_at) VALUES (?,?,?,?,?)", ("100% Atharva", "p@x.com", "h", now, now)); conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM users WHERE name LIKE ?", ("%100%%",)).fetchone()[0] == 1


def test_alter_add_column_is_repeatable_on_postgres(conn):
    conn.execute("ALTER TABLE route_history ADD COLUMN extra_note TEXT"); conn.commit()
    if db.is_postgres():                                     # translated to ADD COLUMN IF NOT EXISTS
        conn.execute("ALTER TABLE route_history ADD COLUMN extra_note TEXT"); conn.commit()
    else:                                                    # SQLite refuses duplicates; app.py wraps this in try/except
        with pytest.raises(sqlite3.OperationalError): conn.execute("ALTER TABLE route_history ADD COLUMN extra_note TEXT")
    assert conn.execute("SELECT COUNT(*) FROM route_history").fetchone()[0] == 0


def test_check_helper(conn):
    assert db.check() is True


def test_url_scheme_normalised(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@h/db"); assert db.database_url().startswith("postgresql://") and db.is_postgres()
    monkeypatch.delenv("DATABASE_URL"); assert not db.is_postgres()
