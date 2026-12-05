"""schema.py - the ONE place that defines the tables (SQLite-style SQL; db.py translates it for PostgreSQL).
Used by app.init_db() and by migrate_sqlite_to_postgres.py. `users` comes first: PostgreSQL checks foreign keys at creation."""

TABLES = [
    """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0,
        max_slope REAL DEFAULT 6.0,
        comfort_weight REAL DEFAULT 0.5,
        disliked_surfaces TEXT DEFAULT '[]',
        route_type TEXT DEFAULT 'balanced',
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS obstacles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lat REAL NOT NULL,
        lng REAL NOT NULL,
        reported_at INTEGER NOT NULL,
        description TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS user_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        profile_name TEXT NOT NULL,
        max_slope REAL DEFAULT 6.0,
        disliked_surfaces TEXT DEFAULT '[]',
        comfort_weight REAL DEFAULT 0.5,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS route_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        start_lat REAL NOT NULL,
        start_lng REAL NOT NULL,
        end_lat REAL NOT NULL,
        end_lng REAL NOT NULL,
        route_length REAL,
        route_time REAL,
        weather_condition TEXT,
        created_at INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )""",
    """CREATE TABLE IF NOT EXISTS ml_training_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hour INTEGER NOT NULL,
        day_of_week INTEGER NOT NULL,
        is_rush_hour INTEGER NOT NULL,
        is_weekend INTEGER NOT NULL,
        obstacle_occurred INTEGER NOT NULL,
        collected_at INTEGER NOT NULL
    )""",
]
NAMES = ["users", "obstacles", "user_profiles", "route_history", "ml_training_data"]


def create_all(conn):
    for ddl in TABLES:
        conn.execute(ddl)
