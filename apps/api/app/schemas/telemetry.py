"""Telemetry schemas with production-safe constraints.

Design principles:
  - Strict event enum allowlist (unknown events → 422).
  - Backend sanitization is mandatory regardless of frontend typing.
  - Sensitive data (prompts, scripts, emails, tokens) is silently dropped.
  - Telemetry is expendable — validation is cheap, storage is best-effort.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, field_validator


class TelemetryEvent(StrEnum):
    """Strict allowlist — Pydantic rejects any value not listed here."""

    GENERATION_FAILURE = "generation_failure"
    COMPARISON_ABANDONMENT = "comparison_abandonment"
    COMPARISON_SELECTED = "comparison_selected"
    AUTH_FAILURE = "auth_failure"
    DASHBOARD_LOAD_ERROR = "dashboard_load_error"
    SCRIPT_UPLOAD_FAILURE = "script_upload_failure"
    DNA_ANALYSIS_FAILURE = "dna_analysis_failure"
    # Sprint 7: Trend Intelligence
    TREND_INGESTION_STARTED = "trend_ingestion_started"
    TREND_INGESTION_FAILED = "trend_ingestion_failed"
    TREND_INGESTION_COMPLETED = "trend_ingestion_completed"
    # Sprint 7 Phase 3: Opportunity Expansion
    OPPORTUNITY_EXPANSION_GENERATED = "opportunity_expansions_generated"
    LOW_NOVELTY_EXPANSION_DETECTED = "low_novelty_expansion_detected"
    GENERIC_ANGLE_FILTERED = "generic_angle_filtered"
    # Phase 5: Pilot Instrumentation
    CREATOR_ACTIVATED = "creator_activated"
    RECOMMENDATION_ACCEPTED = "recommendation_accepted"
    IDEA_PUBLISHED = "idea_published"
    TIME_TO_PUBLISH_SECONDS = "time_to_publish_seconds"
    WEEKLY_ACTIVE_CREATOR = "weekly_active_creator"


# ---------------------------------------------------------------------------
# Sensitive-data detection
# ---------------------------------------------------------------------------

_BLOCKED_KEYS = frozenset({
    "prompt", "script", "body", "hook", "cta", "email",
    "token", "access_token", "refresh_token", "password",
    "secret", "key", "authorization",
})

_SENSITIVE_PATTERNS = [
    re.compile(r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+"),   # JWT tokens
    re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),  # Emails
    re.compile(r"(sk|pk)_(live|test)_[A-Za-z0-9]+"),         # API keys
]

_MAX_CONTEXT_KEYS = 10
_MAX_VALUE_LENGTH = 500


# ---------------------------------------------------------------------------
# Payload model
# ---------------------------------------------------------------------------

class TelemetryPayload(BaseModel):
    """Validated telemetry event.

    The ``context`` dict is sanitised server-side unconditionally — even if the
    frontend type-system already restricts dangerous keys, the backend acts as
    the authoritative gatekeeper.
    """

    event: TelemetryEvent
    context: dict[str, str | int | float | bool | None] = {}

    @field_validator("context")
    @classmethod
    def enforce_context_limits(
        cls, v: dict[str, Any],
    ) -> dict[str, str | int | float | bool | None]:
        """Enforce key-count cap and strip sensitive data.

        Rules applied (in order):
          1. Reject dicts with more than ``_MAX_CONTEXT_KEYS`` entries.
          2. Drop keys whose lowercase name is in ``_BLOCKED_KEYS``.
          3. Drop values matching JWT / email / API-key regex patterns.
          4. Drop values longer than ``_MAX_VALUE_LENGTH`` characters
             (likely prompts or script content).
        """
        if len(v) > _MAX_CONTEXT_KEYS:
            raise ValueError(
                f"context must have at most {_MAX_CONTEXT_KEYS} keys, "
                f"got {len(v)}"
            )

        sanitized: dict[str, str | int | float | bool | None] = {}
        for key, val in v.items():
            # Rule 2 — blocked key names
            if key.lower() in _BLOCKED_KEYS:
                continue

            # Rule 3 + 4 — pattern / length checks on stringified value
            str_val = str(val) if val is not None else ""
            if len(str_val) > _MAX_VALUE_LENGTH:
                continue
            if any(p.search(str_val) for p in _SENSITIVE_PATTERNS):
                continue

            sanitized[key] = val

        return sanitized
