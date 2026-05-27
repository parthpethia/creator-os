"""Trend Intelligence schemas.

Sprint 7 — Phase 1: Live Trend Intelligence Foundation.

Design principles:
  - TrendSignalOut exposes only safe, non-sensitive fields.
  - TrendHealthOut provides freshness/status without leaking internal errors.
  - TrendRefreshResponse gives honest feedback on partial ingestion.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TrendSignalOut(BaseModel):
    """A single trend signal returned from the API."""

    id: str
    source: str
    topic: str
    description: str | None = None
    url: str | None = None
    trend_score: float = 0.0
    momentum_score: float = 0.0
    niche: str | None = None
    fetched_at: datetime
    expires_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class TrendRefreshResponse(BaseModel):
    """Response after triggering a manual trend ingestion."""

    status: str  # "completed", "partial", "failed"
    sources_attempted: list[str]
    sources_succeeded: list[str]
    sources_failed: list[str]
    total_signals_ingested: int
    errors: list[str] = Field(default_factory=list)


class SourceHealthOut(BaseModel):
    """Health status for a single ingestion source."""

    source: str
    last_run_at: datetime | None = None
    last_success: bool | None = None
    last_error: str | None = None
    signals_last_ingested: int = 0


class TrendHealthOut(BaseModel):
    """Overall health of the trend ingestion pipeline."""

    status: str  # "healthy", "degraded", "stale", "no_data"
    total_active_signals: int = 0
    freshest_signal_at: datetime | None = None
    sources: list[SourceHealthOut] = Field(default_factory=list)
