from pathlib import Path

import psycopg

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def apply_schema(conn: psycopg.Connection) -> None:
    """Create all tables. Safe to run twice (IF NOT EXISTS)."""
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
