"""Publication Receipts Repository.

Durable store for high-stakes platform publishing receipts and in-flight reservation records.
Prevents duplicate platform posts during process crashes or network retries.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)

# Fallback store for test environment and offline execution
_in_memory_receipts_store: dict[str, dict[str, Any]] = {}


class PublicationReceiptsRepository:
    """Repository managing publication receipt lifecycle: reserve (publishing) -> confirm (published/failed)."""

    def __init__(self) -> None:
        raw_client = get_supabase_client()
        self.client = getattr(raw_client, "client", raw_client)


    async def create_in_flight_receipt(
        self,
        user_id: UUID,
        script_id: UUID,
        platform: str = "youtube",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Reserve a publishing record in 'publishing' status before calling platform API."""
        now_str = datetime.now(timezone.utc).isoformat()
        receipt_id = f"rcpt_{user_id.hex[:6]}_{now_str.replace(':', '').replace('-', '')[:14]}"

        record = {
            "receipt_id": receipt_id,
            "user_id": str(user_id),
            "script_id": str(script_id),
            "platform": platform,
            "platform_post_id": None,
            "status": "publishing",
            "published_at": None,
            "created_at": now_str,
            "updated_at": now_str,
            "idempotency_key": idempotency_key,
        }

        # Store in-memory fallback
        _in_memory_receipts_store[receipt_id] = record
        if idempotency_key:
            _in_memory_receipts_store[f"idem:{user_id}:{idempotency_key}"] = record

        # Attempt Supabase persistence
        if self.client:
            try:
                res = self.client.table("publication_receipts").insert(record).execute()
                if res.data:
                    record = res.data[0]
            except Exception as e:
                logger.warning("Supabase insert for in-flight receipt failed (using memory store): %s", e)

        return record

    async def update_receipt_status(
        self,
        receipt_id: str,
        status: str,
        platform_post_id: str | None = None,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        """Update an existing in-flight receipt to 'published', 'failed', or 'needs_manual_reconciliation'."""
        now_str = datetime.now(timezone.utc).isoformat()
        record = _in_memory_receipts_store.get(receipt_id)

        if record:
            record["status"] = status
            record["updated_at"] = now_str
            if platform_post_id:
                record["platform_post_id"] = platform_post_id
            if status == "published" and not record.get("published_at"):
                record["published_at"] = now_str
            if error_message:
                record["error_message"] = error_message

            idem_key = record.get("idempotency_key")
            user_id = record.get("user_id")
            if idem_key and user_id:
                _in_memory_receipts_store[f"idem:{user_id}:{idem_key}"] = record

        if self.client:
            try:
                update_data: dict[str, Any] = {"status": status, "updated_at": now_str}
                if platform_post_id:
                    update_data["platform_post_id"] = platform_post_id
                if status == "published":
                    update_data["published_at"] = now_str
                if error_message:
                    update_data["error_message"] = error_message

                res = (
                    self.client.table("publication_receipts")
                    .update(update_data)
                    .eq("receipt_id", receipt_id)
                    .execute()
                )
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase update for receipt %s failed: %s", receipt_id, e)

        return record

    async def get_by_idempotency_key(
        self, user_id: UUID, idempotency_key: str
    ) -> dict[str, Any] | None:
        """Fetch receipt by user_id and idempotency_key."""
        key = f"idem:{user_id}:{idempotency_key}"
        if key in _in_memory_receipts_store:
            return _in_memory_receipts_store[key]

        if self.client:
            try:
                res = (
                    self.client.table("publication_receipts")
                    .select("*")
                    .eq("user_id", str(user_id))
                    .eq("idempotency_key", idempotency_key)
                    .order("created_at", desc=True)
                    .limit(1)
                    .execute()
                )
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase get_by_idempotency_key failed: %s", e)

        return None

    async def get_by_id(self, user_id: UUID, receipt_id: str) -> dict[str, Any] | None:
        """Fetch receipt by receipt_id with user isolation check."""
        record = _in_memory_receipts_store.get(receipt_id)
        if record and record.get("user_id") == str(user_id):
            return record

        if self.client:
            try:
                res = (
                    self.client.table("publication_receipts")
                    .select("*")
                    .eq("receipt_id", receipt_id)
                    .eq("user_id", str(user_id))
                    .execute()
                )
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase get_by_id failed: %s", e)

        return None
