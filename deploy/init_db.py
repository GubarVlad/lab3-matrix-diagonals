"""Initialize an existing deployment database exactly once."""

import os
from pathlib import Path

import psycopg

DB_SCRIPTS = Path(__file__).resolve().parents[1] / "lab4-podcast-catalog" / "db"


def load_sql(filename):
    lines = (DB_SCRIPTS / filename).read_text(encoding="utf-8").strip().splitlines()
    if lines[:2] != [r"\set ON_ERROR_STOP on", "BEGIN;"] or lines[-1] != "COMMIT;":
        raise ValueError(f"Unexpected transaction wrapper in {filename}")
    return "\n".join(lines[2:-1])


def initialize():
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10) as db:
        db.execute("SELECT pg_advisory_xact_lock(200105)")
        db.execute("CREATE SCHEMA IF NOT EXISTS podcasts")
        db.execute("""
            CREATE TABLE IF NOT EXISTS podcasts.deployment_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        result = db.execute(
            "SELECT FROM podcasts.deployment_migrations WHERE version = 1"
        ).fetchone()
        if result is None:
            db.execute(load_sql("02_schema.sql"))
            db.execute(load_sql("03_data.sql"))
            db.execute("INSERT INTO podcasts.deployment_migrations (version) VALUES (1)")


if __name__ == "__main__":
    initialize()
    print("Podcast database is ready")
