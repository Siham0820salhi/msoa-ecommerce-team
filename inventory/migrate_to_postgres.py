import os
import sqlite3

import psycopg

URL = os.getenv("DATABASE_URL", "postgresql://inventory:inventory_pw@localhost:5433/inventory")
rows = sqlite3.connect("inventory.db").execute(
    "SELECT product_id, quantity FROM stock ORDER BY product_id").fetchall()

with psycopg.connect(URL) as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS stock (
        product_id INTEGER PRIMARY KEY,
        quantity INTEGER NOT NULL CHECK (quantity >= 0),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    conn.execute("DELETE FROM stock")
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO stock (product_id, quantity) VALUES (%s, %s)", rows)
print(len(rows), "lignes migrées")