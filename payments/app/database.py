import os
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.config import DATABASE_URL, BASE_DIR


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def resolve_db_path():
    """
    Return the SQLite file the engine actually opens, or None for in-memory.

    LAB 6: init_db() used to hardcode BASE_DIR / "payments.db", which silently
    diverged from DATABASE_URL. In a container that points the database at a
    mounted volume, the schema was created inside the image while the engine
    read the volume, so every query failed with "no such table". Deriving the
    path from the same URL the engine uses keeps the two in step.
    """
    url = make_url(DATABASE_URL)
    if not url.database or url.database == ":memory:":
        return None
    path = Path(url.database)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def init_db():
    """
    Initialise the SQLite database using the official schema.sql and seed.sql
    provided in the lab ZIP file.  The table is created only if it does not
    already exist, and the seed row is inserted with INSERT OR IGNORE so that
    re-starts never duplicate data.
    """
    db_path = resolve_db_path()
    if db_path is None:
        # In-memory database (test suite): the schema is created by SQLAlchemy.
        return
    # The data directory may be an empty mounted volume on first start.
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_path = BASE_DIR / "schema.sql"
    seed_path = BASE_DIR / "seed.sql"

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON")

    # Apply schema (CREATE TABLE … already idempotent via IF NOT EXISTS)
    if schema_path.exists():
        schema_sql = schema_path.read_text(encoding="utf-8")
        # Make CREATE TABLE idempotent
        schema_sql = schema_sql.replace(
            "CREATE TABLE ", "CREATE TABLE IF NOT EXISTS "
        )
        conn.executescript(schema_sql)

    # Apply seed (INSERT OR IGNORE to avoid duplicate-key errors on restart)
    if seed_path.exists():
        seed_sql = seed_path.read_text(encoding="utf-8")
        seed_sql = seed_sql.replace("INSERT INTO ", "INSERT OR IGNORE INTO ")
        conn.executescript(seed_sql)

    conn.commit()
    conn.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
