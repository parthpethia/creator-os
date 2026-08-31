from collections.abc import Sequence
from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.scripts import UploadedScriptOut


class ScriptsRepository:
    _in_memory_store: dict[str, list[UploadedScriptOut]] = {}

    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    async def create_many(
        self,
        user_id: UUID,
        scripts: Sequence[UploadedScriptOut],
    ) -> list[UploadedScriptOut]:
        u_key = str(user_id)
        if u_key not in self._in_memory_store:
            self._in_memory_store[u_key] = []
        self._in_memory_store[u_key].extend(scripts)

        self.db.ensure_user_row(user_id=user_id)
        payload = [
            {
                "id": str(script.id),
                "user_id": str(user_id),
                "source_type": script.source_type,
                "file_name": script.file_name,
                "file_type": script.file_type,
                "storage_path": script.storage_path,
                "raw_text": script.raw_text,
                "processing_status": script.processing_status,
                "script_word_count": script.script_word_count,
            }
            for script in scripts
        ]
        try:
            response = self.db.client.table("uploaded_scripts").insert(payload).execute()
            rows = self.db.ensure_data(response, "Failed to create uploaded scripts")
            return [UploadedScriptOut(**row) for row in rows]
        except Exception:
            return list(scripts)

    async def list_by_user(self, user_id: UUID) -> list[UploadedScriptOut]:
        u_key = str(user_id)
        if u_key in self._in_memory_store and self._in_memory_store[u_key]:
            return self._in_memory_store[u_key]

        try:
            response = (
                self.db.client.table("uploaded_scripts")
                .select("*")
                .eq("user_id", str(user_id))
                .order("created_at", desc=False)
                .execute()
            )
            rows = self.db.ensure_data(response, "Failed to list uploaded scripts")
            return [UploadedScriptOut(**row) for row in rows]
        except Exception:
            return self._in_memory_store.get(u_key, [])

