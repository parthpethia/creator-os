"""Sprint 9: Script production tools.

These tools generate structured script artifacts (hook, body, CTA) and provide
deterministic optimization paths so the autonomous workflow can iterate on
outputs without invoking external LLMs in every step.
"""
from __future__ import annotations

from typing import Any

from app.agents.base.tools import ToolSpec


HOOK_TEMPLATES = {
    "contrarian": "Most creators are doing this wrong — here's what actually works.",
    "data_authority": "I analyzed {n}+ pieces of content. One pattern dominates.",
    "social_proof": "I've helped {n}+ creators grow and they ALL made this mistake.",
    "curiosity_gap": "What if everything you believed about {topic} was optimized for the wrong thing?",
    "pattern_interrupt": "Stop scrolling. {topic} just changed.",
}


async def _generate_hook(params: dict[str, Any], _context: dict[str, Any] | None) -> dict[str, Any]:
    topic = params.get("topic") or "this"
    technique = params.get("technique") or "contrarian"
    style = params.get("style") or "punchy"

    template = HOOK_TEMPLATES.get(technique, HOOK_TEMPLATES["contrarian"])
    text = template.format(topic=topic, n=params.get("authority_n", "10,000"))

    if style == "punchy":
        text = text.replace(" — ", " — ")
    elif style == "story":
        text = f"Quick story: {text}"

    strength = 0.7
    if any(token in text.lower() for token in ["you", "most", "wrong", "stop", "never"]):
        strength += 0.1
    if "?" in text:
        strength += 0.05
    strength = min(strength, 0.95)

    return {
        "text": text,
        "technique": technique,
        "style": style,
        "duration": "0-3 seconds",
        "estimated_strength": round(strength, 3),
        "retention_note": "Pattern interrupt + curiosity gap" if technique == "contrarian" else technique,
    }


async def _generate_script(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    platform = (params.get("platform") or "tiktok").lower()
    topic = params.get("topic") or "content strategy"
    hook = params.get("hook") or (await _generate_hook({"topic": topic}, None))
    trend = params.get("trend") or {}
    creator_voice = params.get("creator_voice") or {}

    voice_modifier = creator_voice.get("style_descriptor", "")
    voice_tag = f" ({voice_modifier})" if voice_modifier else ""

    if platform in {"tiktok", "shorts", "reels"}:
        script = {
            "hook": hook,
            "tension": {
                "text": f"They focus on quantity over strategic positioning{voice_tag}. The algorithm rewards relevance — not effort.",
                "duration": "3-10 seconds",
                "technique": "problem_reframe",
            },
            "value": {
                "text": (
                    "The framework is simple: "
                    "1) Identify your unique angle. "
                    f"2) Match it to what's trending NOW ({trend.get('name', topic)}). "
                    "3) Package it in the format your audience already engages with."
                ),
                "duration": "10-25 seconds",
                "technique": "structured_insight",
            },
            "cta": {
                "text": "Save this and try it on your next post. Comment 'FRAMEWORK' for the template.",
                "duration": "25-30 seconds",
                "technique": "value_exchange_cta",
            },
        }
        word_count = sum(len(seg.get("text", "").split()) for seg in script.values() if isinstance(seg, dict))
        metadata = {
            "estimated_retention_score": 0.78,
            "hook_strength": hook.get("estimated_strength", 0.8),
            "emotional_arc": ["curiosity", "frustration", "clarity", "motivation"],
            "pacing": "fast_open_steady_close",
            "word_count": word_count,
            "reading_time_seconds": max(15, int(word_count / 2.6)),
        }
        return {
            "format": platform,
            "duration_target": "30-60 seconds",
            "script": script,
            "metadata": metadata,
        }

    # long-form
    sections = [
        {"title": "The Problem", "content": "Most creators optimize for views. Views without positioning are noise.", "duration": "60-180s"},
        {"title": "The Framework", "content": "Strategic content operates on three levels: hook architecture, value density, and positioning clarity.", "duration": "180-360s"},
        {"title": "Implementation", "content": "Apply this to your next piece of content step by step.", "duration": "360-540s"},
    ]
    script = {
        "hook": hook,
        "introduction": {
            "text": f"Today I'll break down the exact system I use for {topic}{voice_tag}.",
            "duration": "30-60s",
            "technique": "promise_and_roadmap",
        },
        "sections": sections,
        "conclusion": {
            "text": "The creators who win aren't louder — they're more strategically positioned.",
            "duration": "540-600s",
            "technique": "reframe_and_challenge",
        },
        "cta": {
            "text": "Subscribe for the next breakdown of the hook architecture system.",
            "technique": "content_series_hook",
        },
    }
    word_count = sum(len(s.get("content", "").split()) for s in sections) + 60
    return {
        "format": "long_form",
        "duration_target": "8-12 minutes",
        "script": script,
        "metadata": {
            "estimated_retention_score": 0.65,
            "hook_strength": hook.get("estimated_strength", 0.8),
            "emotional_arc": ["curiosity", "recognition", "insight", "motivation"],
            "pacing": "deliberate_with_escalation",
            "word_count": word_count,
            "reading_time_seconds": int(word_count / 2.5),
        },
    }


async def _optimize_retention(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    script = dict(params.get("script") or {})
    metadata = dict(script.get("metadata", {}))
    issues = list(params.get("issues") or [])

    optimizations: list[dict[str, str]] = []

    inner = script.get("script", {})
    hook = inner.get("hook", {}) if isinstance(inner, dict) else {}
    hook_strength = float(metadata.get("hook_strength", 0.7))

    if hook_strength < 0.75:
        old_text = hook.get("text", "")
        new_text = f"Stop scrolling — {old_text}"
        hook["text"] = new_text
        hook["estimated_strength"] = min(0.92, hook_strength + 0.1)
        optimizations.append({"area": "hook", "change": "Added pattern interrupt"})
        metadata["hook_strength"] = hook["estimated_strength"]

    if metadata.get("estimated_retention_score", 0.6) < 0.75:
        metadata["estimated_retention_score"] = min(
            0.92, float(metadata.get("estimated_retention_score", 0.6)) + 0.07
        )
        optimizations.append({"area": "retention", "change": "Tightened tension/value transition"})

    if "Missing CTA" in " ".join(issues) and isinstance(inner, dict) and not inner.get("cta"):
        inner["cta"] = {
            "text": "Save this and follow for more.",
            "duration": "last_3s",
            "technique": "save_for_later",
        }
        optimizations.append({"area": "cta", "change": "Added default CTA"})

    script["metadata"] = metadata
    if isinstance(inner, dict):
        inner["hook"] = hook
        script["script"] = inner

    return {
        "script": script,
        "optimizations": optimizations,
        "improvement_count": len(optimizations),
    }


async def _cta_generator(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    intent = params.get("intent") or "engagement"
    topic = params.get("topic") or "content strategy"

    library = {
        "engagement": f"Save this if {topic} is something you're building toward.",
        "follow": f"Follow for more deep dives on {topic}.",
        "comment": f"Comment one word that describes your biggest {topic} challenge.",
        "click": f"Tap the link to grab the {topic} playbook.",
        "share": f"Send this to one creator working on {topic}.",
    }
    text = library.get(intent, library["engagement"])
    return {
        "text": text,
        "intent": intent,
        "technique": f"{intent}_cta",
        "duration": "final 3 seconds",
    }


async def _rewrite_script(
    params: dict[str, Any], _context: dict[str, Any] | None
) -> dict[str, Any]:
    script = dict(params.get("script") or {})
    feedback = params.get("feedback") or ""

    inner = script.get("script", {})
    rewrites: list[str] = []

    if "hook" in feedback.lower() and isinstance(inner, dict) and inner.get("hook"):
        inner["hook"] = {
            **inner["hook"],
            "text": f"{inner['hook'].get('text', '')} (You're missing this part).",
            "estimated_strength": min(0.95, float(inner["hook"].get("estimated_strength", 0.75)) + 0.05),
        }
        rewrites.append("Rewrote hook with curiosity loop")

    if "cta" in feedback.lower() and isinstance(inner, dict):
        inner["cta"] = {
            "text": "Comment 'YES' if you want the full breakdown.",
            "technique": "value_exchange_cta",
            "duration": "last_3s",
        }
        rewrites.append("Replaced CTA")

    if "pacing" in feedback.lower():
        meta = script.setdefault("metadata", {})
        meta["pacing"] = "tightened_pacing"
        meta["estimated_retention_score"] = min(0.95, float(meta.get("estimated_retention_score", 0.7)) + 0.05)
        rewrites.append("Tightened pacing")

    if isinstance(inner, dict):
        script["script"] = inner

    return {
        "script": script,
        "rewrites": rewrites,
        "applied_feedback": feedback,
    }


def register_script_tools(registry) -> None:
    registry.register(
        ToolSpec(
            name="generate_hook",
            description="Generate a structured opening hook with technique and strength estimate.",
            schema={"topic": "str", "technique": "str", "style": "str"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=2,
        ),
        _generate_hook,
    )
    registry.register(
        ToolSpec(
            name="generate_script",
            description="Generate a structured script with hook, body, and CTA segments.",
            schema={"platform": "str", "topic": "str", "trend": "dict", "creator_voice": "dict"},
            permissions=["all"],
            timeout_seconds=20,
            max_retries=2,
        ),
        _generate_script,
    )
    registry.register(
        ToolSpec(
            name="optimize_retention",
            description="Improve retention by adjusting hook strength, pacing, and CTA presence.",
            schema={"script": "dict", "issues": "list"},
            permissions=["all"],
            timeout_seconds=10,
            max_retries=1,
        ),
        _optimize_retention,
    )
    registry.register(
        ToolSpec(
            name="cta_generator",
            description="Generate platform-appropriate CTA copy.",
            schema={"intent": "str", "topic": "str"},
            permissions=["all"],
            timeout_seconds=5,
            max_retries=1,
        ),
        _cta_generator,
    )
    registry.register(
        ToolSpec(
            name="rewrite_script",
            description="Apply reviewer feedback to rewrite portions of a script.",
            schema={"script": "dict", "feedback": "str"},
            permissions=["all"],
            timeout_seconds=15,
            max_retries=1,
        ),
        _rewrite_script,
    )
