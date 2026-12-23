"""Connexion centralisée à PostgreSQL pour Inventory."""

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://inventory:inventory_pw@localhost:5433/inventory",
)


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Ouvre une connexion, gère la transaction et ferme la connexion."""
    conn = psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=5,
    )

    try:
        with conn:
            yield conn
    finally:
        conn.close()