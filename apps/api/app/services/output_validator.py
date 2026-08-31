"""Output validation and content moderation services for structured AI responses."""

from __future__ import annotations

import json
import logging
from typing import Any
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

# Basic list of prohibited content flags for automated policy checking
PROHIBITED_TERMS = ["malware", "phishing", "illegal_act_instruction", "hate_speech_flag"]


class ValidationResult(BaseModel):
    is_valid: bool
    data: dict[str, Any] | None = None
    error_message: str | None = None


class OutputValidator:
    """Validates structured JSON AI outputs against expected schemas."""

    def validate_json_schema(self, raw_text: str, schema_model: type[BaseModel] | None = None) -> ValidationResult:
        """Parse JSON text and validate against target Pydantic schema model."""
        if not raw_text or not raw_text.strip():
            return ValidationResult(is_valid=False, error_message="Empty AI output text")

        clean_text = raw_text.strip()
        # Clean markdown code block fences if present (e.g. ```json ... ``` or ``` ... ```)
        if clean_text.startswith("```"):
            lines = clean_text.splitlines()
            if len(lines) >= 2 and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            clean_text = "\n".join(lines).strip()

        try:
            parsed = json.loads(clean_text)
            if not isinstance(parsed, dict):
                return ValidationResult(is_valid=False, error_message="Output is not a valid JSON object")

            if schema_model:
                validated_obj = schema_model.model_validate(parsed)
                return ValidationResult(is_valid=True, data=validated_obj.model_dump())

            return ValidationResult(is_valid=True, data=parsed)

        except json.JSONDecodeError as err:
            logger.warning("JSON decode error validating AI output: %s", err)
            return ValidationResult(is_valid=False, error_message=f"JSONDecodeError: {err}")
        except ValidationError as err:
            logger.warning("Schema validation error on AI output: %s", err)
            return ValidationResult(is_valid=False, error_message=f"ValidationError: {err}")


class ContentModerator:
    """Safety and policy compliance moderator for generated creator content."""

    def check_safety(self, text: str) -> tuple[bool, list[str]]:
        """Check text against policy guardrails.

        Returns (is_safe: bool, flags_found: list[str]).
        """
        if not text:
            return True, []

        lower_text = text.lower()
        flags = [term for term in PROHIBITED_TERMS if term in lower_text]
        is_safe = len(flags) == 0
        if not is_safe:
            logger.warning("ContentModerator flagged text with policy violations: %s", flags)

        return is_safe, flags
