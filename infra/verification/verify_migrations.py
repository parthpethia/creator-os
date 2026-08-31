"""Database Schema & Verification Script.

Validates `infra/supabase/schema.sql` (the canonical consolidated bootstrap script).
When `DATABASE_URL` is set, applies `schema.sql` against PostgreSQL.

Usage:
    python infra/verification/verify_migrations.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SCHEMA_FILE = ROOT_DIR / "infra" / "supabase" / "schema.sql"

REQUIRED_TABLES = [
    "users", "creator_profiles", "uploaded_scripts", "generated_ideas",
    "generated_scripts", "script_performance_snapshots", "script_comparisons",
    "comparison_variants", "usage_logs", "trend_clusters", "trend_signals",
    "trend_embeddings", "creator_niche_profiles", "trend_creator_matches",
    "opportunity_clusters", "expansion_recommendations", "workflow_runs",
    "agent_runs", "agent_tasks", "agent_memory", "workspace_memberships",
    "workflow_versions", "strategy_templates", "creator_platform_connections",
]


def verify_schema_file() -> bool:
    """Validate canonical schema.sql exists and contains expected DDL statements."""
    print("=== Step 1: Validating Consolidated Canonical Schema ===")
    if not SCHEMA_FILE.exists():
        print(f"[FAIL] Canonical schema.sql missing at {SCHEMA_FILE}")
        return False

    sql_text = SCHEMA_FILE.read_text(encoding="utf-8")
    print(f"[PASS] Found canonical schema setup script: {SCHEMA_FILE.name} ({len(sql_text)} bytes)")

    missing_tables = []
    for tbl in REQUIRED_TABLES:
        if f"public.{tbl}" not in sql_text and f"table if not exists {tbl}" not in sql_text:
            missing_tables.append(tbl)

    if missing_tables:
        print(f"[FAIL] Schema missing table definitions: {missing_tables}")
        return False

    print(f"[PASS] All {len(REQUIRED_TABLES)} required table DDL definitions verified in schema.sql")
    return True


def apply_schema_to_db(db_url: str) -> bool:
    """Apply consolidated schema.sql against PostgreSQL database."""
    print("\n=== Step 2: Applying Consolidated Schema to Database ===")
    try:
        import psycopg2
    except ImportError:
        print("[FAIL] psycopg2 required for database execution verification. Install psycopg2-binary.")
        return False

    try:
        conn = psycopg2.connect(db_url)
        conn.autocommit = False
        cur = conn.cursor()

        print(f"Applying canonical schema: {SCHEMA_FILE.name}...")
        sql_text = SCHEMA_FILE.read_text(encoding="utf-8")
        cur.execute(sql_text)
        conn.commit()

        cur.close()
        conn.close()
        print("\n[PASS] Database Setup Verification: ALL TABLES & POLICIES CREATED CLEANLY")
        return True
    except Exception as exc:
        print(f"\n[FAIL] Database schema execution error: {exc}")
        return False


def main() -> None:
    print("Starting Consolidated Database Schema Check...")
    valid = verify_schema_file()
    if not valid:
        sys.exit(1)

    db_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if db_url:
        success = apply_schema_to_db(db_url)
        if not success:
            sys.exit(1)
    else:
        print("\n[NOTE] DATABASE_URL not set. Static schema validation passed.")

    sys.exit(0)


if __name__ == "__main__":
    main()
