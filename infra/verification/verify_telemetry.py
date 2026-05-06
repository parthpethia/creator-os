import os
import sys
import psycopg2

def print_pass(msg):
    print(f"[PASS] {msg}")

def print_fail(msg):
    print(f"[FAIL] {msg}")

def main():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print_fail("DATABASE_URL environment variable is missing.")
        sys.exit(1)

    try:
        conn = psycopg2.connect(db_url)
        conn.autocommit = True
        cur = conn.cursor()
    except Exception as e:
        print_fail("Failed to connect to database.")
        sys.exit(1)

    all_passed = True

    print("\n--- Telemetry Verification ---")

    # 1. Summarize event counts by type
    try:
        cur.execute("SELECT action, count(*) FROM public.usage_logs GROUP BY action ORDER BY count DESC;")
        rows = cur.fetchall()
        print("\n[SUMMARY] Event Counts by Type:")
        if not rows:
            print("  (No telemetry events found in usage_logs)")
        for action, count in rows:
            print(f"  - {action}: {count}")
    except Exception as e:
        print_fail(f"Failed to query usage_logs: {e}")
        sys.exit(1)

    # 2. Verify blocked telemetry keys never appear (prompt, script, email, token)
    blocked_keys = ['prompt', 'script', 'email', 'token']
    
    for key in blocked_keys:
        # JSONB `?` operator checks if string exists as a top-level key
        cur.execute("SELECT count(*) FROM public.usage_logs WHERE metadata ? %s;", (key,))
        count = cur.fetchone()[0]
        if count == 0:
            print_pass(f"No blocked '{key}' keys found in metadata.")
        else:
            print_fail(f"Found {count} logs containing blocked key '{key}'.")
            all_passed = False

    # 3. Detect oversized metadata payloads (> 5KB)
    try:
        cur.execute("SELECT count(*) FROM public.usage_logs WHERE pg_column_size(metadata) > 5120;")
        count_oversized = cur.fetchone()[0]
        if count_oversized == 0:
            print_pass("No oversized metadata payloads (> 5KB) detected.")
        else:
            print_fail(f"Found {count_oversized} logs with oversized metadata payloads (> 5KB).")
            all_passed = False
    except Exception as e:
        print_fail("Failed to check metadata payload sizes.")
        all_passed = False

    # Output final summary only
    if all_passed:
        print("\n[SUMMARY] Telemetry Purity & Safety: ALL PASSED")
        sys.exit(0)
    else:
        print("\n[SUMMARY] Telemetry Purity & Safety: FAILED (See above for details)")
        sys.exit(1)

if __name__ == "__main__":
    main()
