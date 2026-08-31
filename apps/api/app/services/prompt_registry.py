"""Versioned prompt template registry for AI workflows."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class PromptTemplate:
    prompt_id: str
    name: str
    version: str
    template: str
    variables: list[str] = field(default_factory=list)
    evaluation_tags: list[str] = field(default_factory=list)

    def format(self, **kwargs: Any) -> str:
        """Format prompt template with key-value variable arguments."""
        try:
            return self.template.format(**kwargs)
        except KeyError as err:
            logger.warning("Missing variable %s formatting prompt %s (%s)", err, self.prompt_id, self.version)
            return self.template


class PromptRegistry:
    """Registry managing versioned prompt templates across domain tasks."""

    def __init__(self) -> None:
        self._registry: dict[tuple[str, str], PromptTemplate] = {}
        self._register_default_templates()

    def register(self, template: PromptTemplate) -> None:
        """Register a new or updated prompt template."""
        key = (template.name.lower(), template.version.lower())
        self._registry[key] = template

    def get_prompt(self, name: str, version: str = "v1.0") -> PromptTemplate:
        """Retrieve prompt template by name and version string."""
        key = (name.lower(), version.lower())
        if key in self._registry:
            return self._registry[key]

        # Fallback to latest v1.0 version if specific version is missing
        fallback_key = (name.lower(), "v1.0")
        if fallback_key in self._registry:
            return self._registry[fallback_key]

        # Generic default template
        return PromptTemplate(
            prompt_id=f"generic_{name}",
            name=name,
            version=version,
            template="System Instruction for {task}.\nUser Input: {input}",
            variables=["task", "input"],
        )

    def format_prompt(self, name: str, version: str = "v1.0", **kwargs: Any) -> str:
        """Helper to fetch and format prompt template in one step."""
        tmpl = self.get_prompt(name, version)
        return tmpl.format(**kwargs)

    def _register_default_templates(self) -> None:
        """Pre-populate core production prompt templates."""
        self.register(
            PromptTemplate(
                prompt_id="creator_dna_extraction_v1",
                name="creator_dna",
                version="v1.0",
                template=(
                    "You are an expert creator strategist. Analyze the provided creator content and extract a comprehensive Creator DNA profile.\n"
                    "Creator Name: {creator_name}\n"
                    "Niche: {niche}\n"
                    "Sample Content:\n{sample_content}\n\n"
                    "Respond with a JSON object containing tone_of_voice, key_themes, audience_demographics, and content_pillars."
                ),
                variables=["creator_name", "niche", "sample_content"],
                evaluation_tags=["creator_dna", "extraction", "json"],
            )
        )

        self.register(
            PromptTemplate(
                prompt_id="opportunity_expansion_v1",
                name="opportunity_expansion",
                version="v1.0",
                template=(
                    "You are an AI trend strategist. Expand the following trend match into high-converting video opportunity angles.\n"
                    "Trend Name: {trend_name}\n"
                    "Category: {category}\n"
                    "Creator Context: {creator_context}\n\n"
                    "Return a JSON object with 'expansions' containing expansion_type, angle_title, hook, rationale, and novelty_score."
                ),
                variables=["trend_name", "category", "creator_context"],
                evaluation_tags=["opportunity", "expansion", "ranking"],
            )
        )

        self.register(
            PromptTemplate(
                prompt_id="script_generation_v1",
                name="script_generation",
                version="v1.0",
                template=(
                    "Write a high-retention short video script for {platform}.\n"
                    "Topic: {topic}\n"
                    "Target Duration: {duration_seconds} seconds\n"
                    "Tone: {tone}\n\n"
                    "Include a strong hook in the first 3 seconds, a clear core body with value points, and a strong call-to-action."
                ),
                variables=["platform", "topic", "duration_seconds", "tone"],
                evaluation_tags=["script", "generation", "short_form"],
            )
        )


_prompt_registry_instance: PromptRegistry | None = None


def get_prompt_registry() -> PromptRegistry:
    """Singleton getter for global PromptRegistry instance."""
    global _prompt_registry_instance
    if _prompt_registry_instance is None:
        _prompt_registry_instance = PromptRegistry()
    return _prompt_registry_instance
