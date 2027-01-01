import sqlite3
import psycopg2
from pathlib import Path

SQLITE_PATH = Path(__file__).parent / "auth.db"

# 1. Connexion PostgreSQL
pg_conn = psycopg2.connect(
    dbname="auth_db",
    user="postgres",
    password="postgres",
    host="localhost",
    port=5432
)
pg_cur = pg_conn.cursor()

# 2. Création des tables dans PostgreSQL
pg_cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'CUSTOMER',
    created_at VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS revoked_tokens (
    token TEXT PRIMARY KEY,
    revoked_at VARCHAR(50) NOT NULL
);
""")
pg_conn.commit()

# 3. Copie des utilisateurs depuis SQLite
sq_conn = sqlite3.connect(SQLITE_PATH)
sq_cur = sq_conn.cursor()

users = sq_cur.execute("SELECT id, name, email, password_hash, role, created_at FROM users").fetchall()
for u in users:
    pg_cur.execute("""
    INSERT INTO users (id, name, email, password_hash, role, created_at)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (id) DO NOTHING;
    """, u)

# 4. Copie des tokens révoqués
revoked = sq_cur.execute("SELECT token, revoked_at FROM revoked_tokens").fetchall()
for r in revoked:
    pg_cur.execute("""
    INSERT INTO revoked_tokens (token, revoked_at)
    VALUES (%s, %s)
    ON CONFLICT (token) DO NOTHING;
    """, r)

pg_conn.commit()
print(f"✅ Migration réussie : {len(users)} utilisateurs et {len(revoked)} tokens migrés vers PostgreSQL!")

sq_conn.close()
pg_cur.close()
pg_conn.close()