import os, sqlite3, subprocess, sys, pytest
import db
PG = os.getenv("TEST_DATABASE_URL")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

@pytest.mark.skipif(not PG, reason="needs TEST_DATABASE_URL")
def test_migration_copies_rows_is_repeatable_and_keeps_ids_growing(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", PG)
    c = db.connect(); c.execute("DROP SCHEMA public CASCADE"); c.execute("CREATE SCHEMA public"); c.commit(); c.close()
    old = str(tmp_path / "old.db"); s = sqlite3.connect(old)
    from schema import TABLES
    for ddl in TABLES: s.execute(ddl)
    s.execute("INSERT INTO users (id,name,email,password_hash,created_at,updated_at) VALUES (7,'Old User','old@x.com','HASH',1,1)")
    s.execute("INSERT INTO obstacles (id,lat,lng,reported_at,description) VALUES (3,18.94001234567,72.83,100,'steps')")
    s.execute("INSERT INTO route_history (id,user_id,start_lat,start_lng,end_lat,end_lng,created_at) VALUES (1,7,1,2,3,4,5)")
    s.commit(); s.close()
    for _ in range(2):                                               # second run must not duplicate or fail
        r = subprocess.run([sys.executable, os.path.join(ROOT, "migrate_sqlite_to_postgres.py"), old], capture_output=True, text=True,
                           env={**os.environ, "DATABASE_URL": PG}, cwd=ROOT); assert r.returncode == 0, r.stderr + r.stdout
    c = db.connect()
    assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    assert c.execute("SELECT password_hash FROM users WHERE email='old@x.com'").fetchone()[0] == "HASH"       # existing logins keep working
    assert c.execute("SELECT lat FROM obstacles WHERE id=3").fetchone()[0] == 18.94001234567
    new_id = c.execute("INSERT INTO users (name,email,password_hash,created_at,updated_at) VALUES ('New','n@x.com','h',1,1)").lastrowid
    assert new_id == 8                                               # sequence continued after the migrated max id
    c.commit(); c.close()
