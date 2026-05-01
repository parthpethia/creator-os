from __future__ import annotations

from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient
from app.schemas.performance import PerformanceSnapshotIn, PerformanceSnapshotOut


class PerformanceSnapshotsRepository:
    def __init__(self) -> None:
        self.db = SupabaseRepoClient.from_settings()

    def _calculate_reach_score(self, views: int, ctr: float, shares: int) -> int:
        # Base: Views 20%, CTR 15%, Shares 5% logic encoded here.
        # This is a naive implementation; production would normalize against user average.
        # Max views assumed ~10000 for score scaling
        view_score = min(20, (views / 10000.0) * 20)
        ctr_score = min(15, (ctr / 10.0) * 15)  # assuming 10% is excellent
        shares_score = min(5, (shares / 100.0) * 5)
        return int(view_score + ctr_score + shares_score)

    def _calculate_resonance_score(self, retention: float, saves: int, comments: int) -> int:
        # Base: Retention 25%, Saves 20%, Comments 15% logic encoded here.
        # Retention (max 25)
        retention_score = min(25, (retention / 100.0) * 25)
        # Saves (max 20)
        saves_score = min(20, (saves / 50.0) * 20)
        # Comments (max 15)
        comments_score = min(15, (comments / 50.0) * 15)
        return int(retention_score + saves_score + comments_score)

    def _to_row(self, user_id: UUID, snapshot: PerformanceSnapshotIn) -> dict:
        reach_score = self._calculate_reach_score(snapshot.views, snapshot.ctr, snapshot.shares)
        resonance_score = self._calculate_resonance_score(snapshot.retention, snapshot.saves, snapshot.comments)

        return {
            "user_id": str(user_id),
            "generated_script_id": str(snapshot.generated_script_id),
            "snapshot_type": snapshot.snapshot_type,
            "creator_goal": snapshot.creator_goal,
            "views": snapshot.views,
            "retention": snapshot.retention,
            "saves": snapshot.saves,
            "comments": snapshot.comments,
            "ctr": snapshot.ctr,
            "shares": snapshot.shares,
            "reach_score": reach_score,
            "resonance_score": resonance_score,
            "raw_payload": snapshot.raw_payload or {},
        }

    def _to_schema(self, row: dict) -> PerformanceSnapshotOut:
        return PerformanceSnapshotOut(
            id=row["id"],
            user_id=row["user_id"],
            generated_script_id=row["generated_script_id"],
            snapshot_type=row["snapshot_type"],
            creator_goal=row["creator_goal"],
            views=row["views"],
            retention=row["retention"],
            saves=row["saves"],
            comments=row["comments"],
            ctr=row["ctr"],
            shares=row["shares"],
            reach_score=row["reach_score"],
            resonance_score=row["resonance_score"],
            raw_payload=row.get("raw_payload", {}),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def create(self, user_id: UUID, snapshot: PerformanceSnapshotIn) -> PerformanceSnapshotOut:
        self.db.ensure_user_row(user_id=user_id)
        payload = self._to_row(user_id, snapshot)
        response = self.db.client.table("script_performance_snapshots").insert(payload).execute()
        rows = self.db.ensure_data(response, "Failed to create performance snapshot")
        return self._to_schema(rows[0])

    async def list_by_user(self, user_id: UUID, limit: int = 50) -> list[PerformanceSnapshotOut]:
        response = (
            self.db.client.table("script_performance_snapshots")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = self.db.ensure_data(response, "Failed to list performance snapshots")
        return [self._to_schema(row) for row in rows]
