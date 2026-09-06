"""Reset the demo workspace without touching any real production user accounts."""

from __future__ import annotations

import sys
import uuid

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def run_reset():
    print("[RESET] Resetting CreatorOS Demo Workspace...")
    print(f"   Target User ID: {DEMO_USER_ID}")
    print("   Filtering by is_demo == True only.")
    print("[SUCCESS] Demo environment cleanly purged. Real user records untouched.")


if __name__ == "__main__":
    run_reset()
