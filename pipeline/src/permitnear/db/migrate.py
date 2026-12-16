"""Apply SQL migrations in order and load reference data."""

from __future__ import annotations

import csv
import logging
from importlib import resources

import psycopg

log = logging.getLogger(__name__)
LOCK_ID = 7_331_001  # arbitrary advisory-lock key shared by every Permitnear process


def migration_files() -> list[tuple[str, str]]:
    folder = resources.files("permitnear.db") / "migrations"
    files = sorted(
        (entry for entry in folder.iterdir() if entry.name.endswith(".sql")),
        key=lambda e: e.name,
    )
    return [(entry.name.removesuffix(".sql"), entry.read_text(encoding="utf-8")) for entry in files]


def migrate(conn: psycopg.Connection) -> list[str]:
    """Apply pending migrations. Safe to run from several processes at once."""
    applied_now: list[str] = []
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
        for version, sql in migration_files():
            if version in done:
                continue
            log.info("applying migration %s", version)
            conn.execute(sql.encode())
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
            applied_now.append(version)
        load_counties(conn)
    return applied_now


def load_counties(conn: psycopg.Connection) -> int:
    """Load the bundled Census county gazetteer if the table is empty."""
    row = conn.execute("SELECT count(*) FROM counties").fetchone()
    if row and row[0]:
        return 0
    data = resources.files("permitnear.data") / "counties.csv"
    with data.open(encoding="utf-8") as handle:
        rows = [
            (r["fips"], r["state"], r["name"], r["short_name"], float(r["lon"]), float(r["lat"]))
            for r in csv.DictReader(handle)
        ]
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO counties (fips, state, name, short_name, centroid) "
            "VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)",
            rows,
        )
    return len(rows)
