"""Migration consistency verification script.

Ensures `infra/supabase/schema.sql` is the canonical bootstrap, followed by
numbered migrations continuing from `00003` through `00019+` in numerical order.
When `DATABASE_URL` is set, executes the full sequence against PostgreSQL.

Usage:
    python infra/verification/verify_migrations.py
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SCHEMA_FILE = ROOT_DIR / "infra" / "supabase" / "schema.sql"
MIGRATIONS_DIR = ROOT_DIR / "infra" / "supabase" / "migrations"


def get_migration_files() -> list[tuple[int, Path]]:
    """Collect and sort all migration SQL files by numerical prefix."""
    if not MIGRATIONS_DIR.exists():
        print(f"[FAIL] Migrations directory does not exist: {MIGRATIONS_DIR}")
        sys.exit(1)

    files: list[tuple[int, Path]] = []
    pattern = re.compile(r"^(\d{5})_.*\.sql$")

    for p in MIGRATIONS_DIR.glob("*.sql"):
        match = pattern.match(p.name)
        if match:
            seq = int(match.group(1))
            files.append((seq, p))
        else:
            print(f"[WARN] Non-matching migration filename pattern: {p.name}")

    files.sort(key=lambda x: x[0])
    return files


def verify_file_sequence(migrations: list[tuple[int, Path]]) -> bool:
    """Verify schema.sql exists and migrations follow numerical sequence from 00003."""
    all_ok = True
    print("=== Step 1: Validating Migration Sequence & Syntax ===")

    if not SCHEMA_FILE.exists():
        print(f"[FAIL] Canonical bootstrap schema.sql missing at {SCHEMA_FILE}")
        all_ok = False
    else:
        print(f"[PASS] Found canonical schema bootstrap: {SCHEMA_FILE.name}")

    if not migrations:
        print("[FAIL] No migration SQL files found!")
        return False

    prev_seq = 2  # Bootstrap is assumed to cover 00001/00002 or base schema
    for seq, path in migrations:
        if seq <= prev_seq:
            print(f"[FAIL] Migration sequence error: {path.name} (seq {seq}) <= previous ({prev_seq})")
            all_ok = False
        else:
            print(f"[PASS] Valid migration sequence [{seq:05d}]: {path.name}")
        prev_seq = seq

    return all_ok


def apply_migrations_to_db(db_url: str, migrations: list[tuple[int, Path]]) -> bool:
    """Apply schema.sql and all migrations in order against a live Postgres DB."""
    print("\n=== Step 2: Applying Migrations to Database ===")
    try:
        import psycopg2
    except ImportError:
        print("[FAIL] psycopg2 is required for database execution verification. Install psycopg2-binary.")
        return False

    try:
        conn = psycopg2.connect(db_url)
        conn.autocommit = False
        cur = conn.cursor()

        # 1. Execute canonical schema bootstrap
        print(f"Applying canonical bootstrap: {SCHEMA_FILE.name}...")
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        cur.execute(schema_sql)
        conn.commit()
        print(f"[PASS] Successfully applied {SCHEMA_FILE.name}")

        # 2. Execute each migration in numerical order
        for seq, path in migrations:
            print(f"Applying migration [{seq:05d}]: {path.name}...")
            mig_sql = path.read_text(encoding="utf-8")
            cur.execute(mig_sql)
            conn.commit()
            print(f"[PASS] Successfully applied {path.name}")

        cur.close()
        conn.close()
        print("\n[PASS] Database Migration Consistency Verification: ALL MIGRATIONS APPLIED CLEANLY")
        return True
    except Exception as exc:
        print(f"\n[FAIL] Database migration execution error: {exc}")
        return False


def main() -> None:
    print("Starting Migration Consistency Check...")
    migrations = get_migration_files()

    sequence_valid = verify_file_sequence(migrations)
    if not sequence_valid:
        print("\n[FAIL] Migration sequence validation failed.")
        sys.exit(1)

    db_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if db_url:
        success = apply_migrations_to_db(db_url, migrations)
        if not success:
            sys.exit(1)
    else:
        print("\n[NOTE] DATABASE_URL not set. Static migration sequence verification passed.")

    sys.exit(0)


if __name__ == "__main__":
    main()
