"""Alert Manager Service for Phase 5 Beta Hardening.

Provides centralized structured alerting for:
  - Security events (cross-tenant violations, tampered identity tokens, missing permissions)
  - Workflow & Celery task execution failures
  - OAuth token refresh failures
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import UUID

logger = logging.getLogger("creatoros.alert_manager")


class AlertManagerService:
    """Singleton service for real-time operational alerting."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AlertManagerService, cls).__new__(cls)
            cls._instance._alerts_history: List[Dict[str, Any]] = []
        return cls._instance

    def dispatch_alert(
        self,
        category: str,  # "security", "workflow", "oauth"
        severity: str,  # "CRITICAL", "WARNING", "INFO"
        title: str,
        details: Dict[str, Any],
        creator_id: UUID | str | None = None,
    ) -> Dict[str, Any]:
        """Record and log structured operational alert."""
        alert_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "category": category,
            "severity": severity,
            "title": title,
            "details": details,
            "creator_id": str(creator_id) if creator_id else None,
        }

        self._alerts_history.append(alert_record)

        log_msg = f"ALERT [{severity}] [{category.upper()}] {title} | Details: {details}"
        if severity == "CRITICAL":
            logger.error(log_msg)
        elif severity == "WARNING":
            logger.warning(log_msg)
        else:
            logger.info(log_msg)

        return alert_record

    def get_recent_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieve recent alerts for support/ops monitoring."""
        return self._alerts_history[-limit:]

    def clear_alerts(self) -> None:
        """Clear alerts history (used in tests)."""
        self._alerts_history.clear()

    def trigger_test_alert(self) -> Dict[str, Any]:
        """Trigger a synthetic test alert to verify live alerting pipeline."""
        return self.dispatch_alert(
            category="security",
            severity="CRITICAL",
            title="Phase 5 Synthetic Test Alert",
            details={"source": "test_harness", "verification": "active"},
        )


alert_manager = AlertManagerService()
