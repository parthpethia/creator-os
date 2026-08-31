"""Phase 5 Backup & Restore Verification Test Suite.

Validates that full backup snapshots can be captured, restored into clean targets,
and verified for data hash & audit log hash-chain integrity.
"""

import pytest
from scripts.backup_restore_drill import execute_backup_restore_drill


@pytest.mark.asyncio
async def test_backup_restore_drill_execution_and_audit_integrity():
    """Verify execution of full backup -> restore -> hash & audit log verification drill."""
    results = await execute_backup_restore_drill()

    assert results["drill_status"] == "SUCCESS"
    assert results["hash_match"] is True
    assert results["audit_log_integrity_verified"] is True
    assert results["audit_log_count_before"] > 0
    assert results["audit_log_count_after"] == results["audit_log_count_before"]
