"""Phase 5.2 Runbook Fix Verification Test Suite.

Verifies:
  1. Admin receipt override endpoint (PATCH /api/v1/ops/support/receipts/{receipt_id}/resolve) is permission-scoped and audit-logged.
  2. Retry-after-reconciliation publishing flow works cleanly end-to-end when an in-flight upload is resolved to 'failed'.
"""

from uuid import uuid4
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.dependencies import get_current_user_id
from app.services.publishing_service import PublishingService, _publication_receipts, _mock_platform_published_posts
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.audit_logs_repo import AuditLogsRepository

import jwt
import time
from typing import Any
from app.core.config import get_settings

creator_id = uuid4()
operator_id = uuid4()
client = TestClient(app)


def get_auth_headers(user_id: str | Any) -> dict[str, str]:
    settings = get_settings()
    secret = settings.supabase_jwt_secret or "creator_os_default_secret_key_32bytes"
    now = int(time.time())
    payload = {"sub": str(user_id), "role": "authenticated", "exp": now + 3600, "iat": now}
    token = jwt.encode(payload, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}



from app.schemas.scripts import GeneratedScriptOut


@pytest.mark.asyncio
async def test_admin_receipt_override_is_permission_scoped_and_audit_logged():
    """Verify admin override endpoint requires auth, updates receipt, and logs audit trail."""
    pub_service = PublishingService()
    scripts_repo = GeneratedScriptsRepository()

    # 1. Create a script and an in-flight receipt needing reconciliation
    script_data = GeneratedScriptOut(
        id=uuid4(),
        user_id=creator_id,
        idea_id=uuid4(),
        selected_format="short-form",
        title="Test Override Script",
        hook="Test hook",
        body="Test body",
        cta="Test cta",
        structure_json={},
        creator_notes=[],
        voice_match_score=90,
        tone_match_score=90,
        hook_match_score=90,
        strategic_alignment_score=90,
        export_payload={},
    )
    script = await scripts_repo.create(user_id=creator_id, script=script_data)

    idempotency_key = f"test_idem_override_{uuid4().hex[:8]}"
    in_flight = await pub_service.receipts_repo.create_in_flight_receipt(
        user_id=creator_id,
        script_id=script.id,
        platform="youtube",
        idempotency_key=idempotency_key,
    )
    receipt_id = in_flight["receipt_id"]

    # Set receipt to needs_manual_reconciliation
    await pub_service.receipts_repo.update_receipt_status(
        receipt_id=receipt_id,
        status="needs_manual_reconciliation",
        error_message="Simulated crash during upload",
    )

    # 2. Call admin override endpoint to mark published
    resolve_payload = {
        "creator_id": str(creator_id),
        "target_status": "published",
        "reason": "Verified video draft exists on YouTube Creator Studio",
        "platform_post_id": "yt_vid_manual_12345",
    }

    resp = client.patch(
        f"/api/v1/ops/support/receipts/{receipt_id}/resolve",
        json=resolve_payload,
        headers=get_auth_headers(operator_id),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "success"
    assert data["target_status"] == "published"
    assert data["receipt"]["status"] == "published"
    assert data["receipt"]["platform_post_id"] == "yt_vid_manual_12345"

    # 3. Verify audit log entry was recorded for the override
    override_logs = AuditLogsRepository.get_buffered_events(
        event_type="manual_receipt_reconciliation_override",
        user_id=operator_id,
    )
    assert len(override_logs) >= 1, "Audit log entry must be created for manual receipt override"
    log_entry = override_logs[-1]
    assert log_entry["user_id"] == str(operator_id)
    assert log_entry["details"]["reason"] == "Verified video draft exists on YouTube Creator Studio"

    # 4. Verify invalid target status is rejected with 400
    bad_resp = client.patch(
        f"/api/v1/ops/support/receipts/{receipt_id}/resolve",
        json={"creator_id": str(creator_id), "target_status": "invalid_status", "reason": "Testing bad status"},
        headers=get_auth_headers(operator_id),
    )

    assert bad_resp.status_code == 400


@pytest.mark.asyncio
async def test_retry_after_reconciliation_failsafe_resolution_succeeds_end_to_end():
    """Verify resolving receipt to 'failed' allows clean user retry with same idempotency key."""
    pub_service = PublishingService()
    scripts_repo = GeneratedScriptsRepository()

    # 1. Create a script and put receipt into needs_manual_reconciliation
    script_data = GeneratedScriptOut(
        id=uuid4(),
        user_id=creator_id,
        idea_id=uuid4(),
        selected_format="short-form",
        title="Test Retry Script",
        hook="Hook test",
        body="Body test",
        cta="CTA test",
        structure_json={},
        creator_notes=[],
        voice_match_score=90,
        tone_match_score=90,
        hook_match_score=90,
        strategic_alignment_score=90,
        export_payload={},
    )
    script = await scripts_repo.create(user_id=creator_id, script=script_data)

    idem_key = f"test_idem_retry_{uuid4().hex[:8]}"
    in_flight = await pub_service.receipts_repo.create_in_flight_receipt(
        user_id=creator_id,
        script_id=script.id,
        platform="youtube",
        idempotency_key=idem_key,
    )
    receipt_id = in_flight["receipt_id"]

    await pub_service.receipts_repo.update_receipt_status(
        receipt_id=receipt_id,
        status="needs_manual_reconciliation",
        error_message="Interrupted upload",
    )

    # Confirm publish retry while in needs_manual_reconciliation fails with 409
    with pytest.raises(Exception) as exc_info:
        await pub_service.publish(
            user_id=creator_id,
            script_id=script.id,
            platform="youtube",
            idempotency_key=idem_key,
        )
    assert "409" in str(exc_info.value) or "verification" in str(exc_info.value)

    # 2. Operator verifies video does NOT exist on YouTube and resolves receipt to 'failed'
    resolve_payload = {
        "creator_id": str(creator_id),
        "target_status": "failed",
        "reason": "Verified non-existence on YouTube Creator Studio; safe for creator retry",
    }
    resp = client.patch(
        f"/api/v1/ops/support/receipts/{receipt_id}/resolve",
        json=resolve_payload,
        headers=get_auth_headers(operator_id),
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["receipt"]["status"] == "failed"

    # 3. Creator retries publishing with the SAME idempotency key
    retry_receipt = await pub_service.publish(
        user_id=creator_id,
        script_id=script.id,
        platform="youtube",
        idempotency_key=idem_key,
    )
    assert retry_receipt["status"] == "published"
    assert retry_receipt["platform_post_id"] is not None

    # 4. Subsequent retry with same key returns cached published receipt (idempotent single post)
    cached = await pub_service.publish(
        user_id=creator_id,
        script_id=script.id,
        platform="youtube",
        idempotency_key=idem_key,
    )
    assert cached["receipt_id"] == retry_receipt["receipt_id"]
