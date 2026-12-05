"""Copy your existing local data (database.db) into the new PostgreSQL database. Safe to run more than once.

    1. set DATABASE_URL to your Neon connection string (same value you put in Render)
    2. python migrate_sqlite_to_postgres.py                 (or: ... path\\to\\database.db)

Rows that already exist (same id) are skipped, so a second run does not create duplicates."""
import os, sqlite3, sys
import db
from schema import NAMES, create_all


def main(path):
    if not db.is_postgres():
        sys.exit("DATABASE_URL is not set to a postgresql:// address. Nothing to migrate to.")
    if not os.path.exists(path):
        sys.exit(f"Cannot find {path}")
    src = sqlite3.connect(path)
    src.row_factory = sqlite3.Row
    dst = db.connect()
    create_all(dst); dst.commit()
    for table in NAMES:
        try:
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
        except sqlite3.OperationalError:
            print(f"{table:18} not in the old database, skipped"); continue
        dest_cols = {r[1] for r in dst.execute(f"PRAGMA table_info({table})")}
        cols = [c for c in (rows[0].keys() if rows else []) if c in dest_cols]
        copied = 0
        for r in rows:
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) ON CONFLICT (id) DO NOTHING"
            if dst.execute(sql, tuple(r[c] for c in cols)).lastrowid is not None:
                copied += 1
        dst.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1), (SELECT COUNT(*) > 0 FROM {table}))")
        dst.commit()
        print(f"{table:18} {copied:5} copied, {len(rows) - copied:5} already there")
    dst.close(); src.close()
    print("Done. Log in on the live site with an account you made locally to check.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "database.db")
