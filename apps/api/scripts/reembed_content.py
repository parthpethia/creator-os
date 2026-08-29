"""Migration script to re-embed existing stored content in creator_voice_embeddings and agent_memory.

Usage:
    python -m apps.api.scripts.reembed_content
"""

from __future__ import annotations

import asyncio
import logging

from app.repos.supabase_client import SupabaseRepoClient
from app.services.embedding_service import EmbeddingService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def reembed_voice_embeddings(db: SupabaseRepoClient, service: EmbeddingService) -> int:
    """Re-embed chunks in creator_voice_embeddings."""
    try:
        res = db.client.table("creator_voice_embeddings").select("id, text_chunk").execute()
        rows = res.data or []
        if not rows:
            logger.info("No voice embedding rows found to re-embed.")
            return 0

        logger.info("Re-embedding %d voice embedding chunks...", len(rows))
        updated = 0
        for row in rows:
            chunk_id = row["id"]
            text = row.get("text_chunk", "")
            if not text:
                continue
            vector, source, tokens = service.get_embedding_with_meta(text)
            db.client.table("creator_voice_embeddings").update({
                "embedding": str(vector),
                "token_count": tokens,
            }).eq("id", chunk_id).execute()
            updated += 1

        logger.info("Successfully re-embedded %d voice embedding chunks (Source: %s).", updated, source)
        return updated
    except Exception as exc:
        logger.warning("Voice embeddings re-embedding encountered error: %s", exc)
        return 0


async def reembed_agent_memory(db: SupabaseRepoClient, service: EmbeddingService) -> int:
    """Re-embed content in agent_memory."""
    try:
        res = db.client.table("agent_memory").select("id, content").execute()
        rows = res.data or []
        if not rows:
            logger.info("No agent memory rows found to re-embed.")
            return 0

        logger.info("Re-embedding %d agent memory entries...", len(rows))
        updated = 0
        for row in rows:
            mem_id = row["id"]
            content = row.get("content", "")
            if not content:
                continue
            vector, source, _ = service.get_embedding_with_meta(content)
            db.client.table("agent_memory").update({
                "embedding": str(vector),
            }).eq("id", mem_id).execute()
            updated += 1

        logger.info("Successfully re-embedded %d agent memory entries.", updated)
        return updated
    except Exception as exc:
        logger.warning("Agent memory re-embedding encountered error: %s", exc)
        return 0


async def main() -> None:
    logger.info("Starting database re-embedding migration...")
    try:
        db = SupabaseRepoClient.from_settings()
    except Exception as exc:
        logger.error("Database connection unavailable: %s", exc)
        return

    service = EmbeddingService()
    voice_count = await reembed_voice_embeddings(db, service)
    memory_count = await reembed_agent_memory(db, service)

    logger.info(
        "Re-embedding migration completed successfully. Voice chunks updated: %d, Memory rows updated: %d.",
        voice_count,
        memory_count,
    )


if __name__ == "__main__":
    asyncio.run(main())
