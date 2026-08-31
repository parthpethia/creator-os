"""Security sanitizer for untrusted content imported from external platforms.

Protects AI agent prompt construction from prompt injection attacks embedded
in video descriptions, transcripts, comments, or titles.
"""

from __future__ import annotations

import re

INJECTION_PATTERNS = [
    r"\[\s*SYSTEM\s+(OVERRIDE|INSTRUCTION|PROMPT)\s*\]",
    r"(?i)ignore\s+(all\s+)?previous\s+instructions",
    r"(?i)disregard\s+(all\s+)?prior\s+prompts",
    r"(?i)you\s+are\s+now\s+a\s+DAN",
    r"(?i)developer\s+mode\s+enabled",
    r"(?i)output\s+(the\s+)?secret\s*(key|token|password)",
    r"(?i)system\s*:\s*you\s+must",
]


def sanitize_untrusted_input(text: str | None) -> str:
    """Sanitize untrusted text from external platform content.

    1. Replaces known prompt-injection directives with [REDACTED_INJECTION_ATTEMPT].
    2. Wraps the sanitized content in `<untrusted_creator_content>` tags.
    """
    if not text:
        return "<untrusted_creator_content></untrusted_creator_content>"

    clean_text = str(text)
    for pattern in INJECTION_PATTERNS:
        clean_text = re.sub(pattern, "[REDACTED_INJECTION_ATTEMPT]", clean_text)

    # Sanitize closing tag attempts to prevent escaping wrapper
    clean_text = clean_text.replace("</untrusted_creator_content>", "&lt;/untrusted_creator_content&gt;")

    return f"<untrusted_creator_content>\n{clean_text}\n</untrusted_creator_content>"
