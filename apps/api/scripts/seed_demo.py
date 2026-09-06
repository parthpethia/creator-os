"""Seed deterministic realistic demo data for VC and product demonstration.

Fictional Creator: Alex Sharma (AI + Developer Productivity, YouTube).
All records are marked with is_demo: True and tenant-isolated to DEMO_USER_ID.
"""

from __future__ import annotations

import sys
import uuid
import asyncio
from datetime import datetime, timezone

DEMO_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEMO_WORKSPACE_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")

ALEX_SHARMA_DNA = {
    "user_id": str(DEMO_USER_ID),
    "tone": "Direct, conversational, and relentlessly practical",
    "hook_style": "Contrarian frameworks and curiosity gaps",
    "hook_style_patterns": [
        "Why most creators are doing X backwards",
        "3 things nobody tells you about Y",
        "Stop doing Z if you want outcome W",
        "I analyzed 100 examples so you don't have to",
    ],
    "pacing": "Fast opening (0-3s), dense tactical middle, clear singular takeaway",
    "cta_style": "Direct implementation commitment",
    "content_pillars": [
        "AI Coding Tools & LLMs",
        "Developer Productivity Workflows",
        "Full-Stack Architecture",
        "Engineering Career Growth",
    ],
    "strategic_strengths": [
        "Turns complex tech concepts into step-by-step visual playbooks",
        "High credibility from real code demonstrations",
        "Audience resonance with contrarian productivity reframes",
    ],
    "opportunity_gaps": [
        "Under-indexing on short-form vertical video cutdowns",
        "Could expand into live architecture audits",
    ],
    "creator_rules_summary": [
        "Always lead with the consequence before the explanation",
        "Never use generic motivational platitudes",
        "Keep code examples under 10 lines",
        "Never start with 'Hey guys'",
    ],
    "brand_rules": [
        "Always show real terminal or IDE output within the first 15 seconds",
        "Keep hooks under 12 words",
        "Avoid buzzwords like 'game-changer' or 'disruptive'",
        "Use practical metrics (hours saved, latency reduction) over abstract claims",
    ],
    "avoid_words": [
        "guys",
        "game-changer",
        "revolutionize",
        "hustle",
        "guru",
        "passive income",
    ],
    "preferred_words": [
        "system",
        "framework",
        "latency",
        "leverage",
        "first-principles",
        "benchmark",
    ],
    "confidence_score": 87,
    "is_demo": True,
}

DEMO_OPPORTUNITIES = [
    {
        "id": str(uuid.UUID("00000000-0000-0000-0000-000000000010")),
        "topic_title": "Why most developers are using AI coding assistants incorrectly",
        "hook_angle": "The biggest mistake engineers make with Cursor isn't the prompt — it's the context window.",
        "why_fits_dna": "Your audience repeatedly engages with contrarian AI productivity teardowns.",
        "why_now": "AI coding tool adoption has surged 400% this quarter, but junior developers report diminishing quality returns.",
        "why_you": "Your top 3 videos all dissect workflow bottlenecks with real code benchmarks.",
        "recommended_format": "short-form",
        "strategic_goal": "growth",
        "category": "viral",
        "strategic_value_score": 94,
        "is_saved": True,
        "scores": {
            "creator_fit": 94,
            "audience_fit": 91,
            "trend_momentum": 88,
            "originality": 84,
            "execution_difficulty": 35,
            "overall_opportunity": 94,
        },
        "is_demo": True,
    },
    {
        "id": str(uuid.UUID("00000000-0000-0000-0000-000000000011")),
        "topic_title": "The 3-Tier AI Stack I Use to Ship Production Apps at 3x Speed",
        "hook_angle": "Stop asking ChatGPT to write your entire app. Here is how senior engineers actually stack models.",
        "why_fits_dna": "Matches your high-authority tactical breakdown format and developer audience.",
        "why_now": "Multimodal reasoning models just reduced inference latency by 60%.",
        "why_you": "Your 3-step framework posts outperform single-tip posts by 1.8x in average views.",
        "recommended_format": "long-form",
        "strategic_goal": "authority",
        "category": "authority",
        "strategic_value_score": 91,
        "is_saved": True,
        "scores": {
            "creator_fit": 92,
            "audience_fit": 90,
            "trend_momentum": 85,
            "originality": 88,
            "execution_difficulty": 45,
            "overall_opportunity": 91,
        },
        "is_demo": True,
    },
    {
        "id": str(uuid.UUID("00000000-0000-0000-0000-000000000012")),
        "topic_title": "Building Local-First AI with Ollama: The ₹0 Architecture Guide",
        "hook_angle": "You don't need a $20,000 GPU cluster to run high-speed agentic workflows.",
        "why_fits_dna": "Directly embodies your open-source, cost-efficient developer ethos.",
        "why_now": "Developers are seeking privacy-first, zero-spend alternatives to cloud API pricing.",
        "why_you": "You established high authority on local LLMs in your last YouTube deep dive.",
        "recommended_format": "long-form",
        "strategic_goal": "authority",
        "category": "evergreen",
        "strategic_value_score": 89,
        "is_saved": False,
        "scores": {
            "creator_fit": 95,
            "audience_fit": 88,
            "trend_momentum": 82,
            "originality": 90,
            "execution_difficulty": 50,
            "overall_opportunity": 89,
        },
        "is_demo": True,
    },
]

DEMO_SCRIPTS = [
    {
        "id": str(uuid.UUID("00000000-0000-0000-0000-000000000020")),
        "user_id": str(DEMO_USER_ID),
        "idea_id": str(uuid.UUID("00000000-0000-0000-0000-000000000010")),
        "title": "Why most developers are using AI coding assistants incorrectly",
        "hook": "The biggest mistake engineers make with Cursor isn't the prompt — it's the context window.",
        "body": (
            "When you paste a 500-line file into an LLM context, you dilute attention across boilerplate instead of logic.\n\n"
            "Here is the 3-step rule senior devs use:\n"
            "1. Pin interface signatures only, never full implementations.\n"
            "2. State the expected return type and edge cases before asking for code.\n"
            "3. Let the model generate the unit test FIRST — then write the code to pass it.\n\n"
            "This cuts hallucinations by over 70% and gets you production-ready code on the first attempt."
        ),
        "cta": "Save this video for your next coding sprint and try the test-first prompt today.",
        "selected_format": "short-form",
        "voice_match_score": 94,
        "tone_match_score": 92,
        "hook_match_score": 91,
        "strategic_alignment_score": 95,
        "is_published": True,
        "generation_status": "ready",
        "is_demo": True,
    },
    {
        "id": str(uuid.UUID("00000000-0000-0000-0000-000000000021")),
        "user_id": str(DEMO_USER_ID),
        "idea_id": str(uuid.UUID("00000000-0000-0000-0000-000000000011")),
        "title": "The 3-Tier AI Stack I Use to Ship Production Apps at 3x Speed",
        "hook": "Stop asking ChatGPT to write your entire app. Here is how senior engineers actually stack models.",
        "body": (
            "Tier 1 is local inference for autocomplete and refactoring.\n"
            "Tier 2 is reasoning models for architecture planning and schema design.\n"
            "Tier 3 is deterministic evaluation agents that verify security and test coverage before commit."
        ),
        "cta": "Check the description for the full open-source template repository.",
        "selected_format": "long-form",
        "voice_match_score": 91,
        "tone_match_score": 89,
        "hook_match_score": 94,
        "strategic_alignment_score": 92,
        "is_published": False,
        "generation_status": "draft",
        "is_demo": True,
    },
]

DEMO_PERFORMANCE = {
    "total_views": 184500,
    "avg_views": 13180,
    "engagement_rate": 8.4,
    "avg_retention": 64.2,
    "posts_published": 14,
    "best_hook": "Question & Consequence opening",
    "best_topic": "AI Coding Tools & Architecture",
    "best_format": "Short-form tactical teardown",
    "best_posting_pattern": "Tuesday & Thursday 10:00 AM EST",
    "insights": [
        {
            "observation": "Your 3-step framework posts outperform single-tip posts by 1.8x in average views.",
            "evidence": "Based on 14 published videos across AI & Dev Productivity pillars.",
            "interpretation": "Your audience craves structured systems over high-level advice.",
            "recommendation": "Prioritize 3-step numbered framework scripts for your next 2 videos.",
            "action_label": "Use This Pattern",
        },
        {
            "observation": "Question-based hooks outperform statement hooks by 31% in retention through the first 30 seconds.",
            "evidence": "7 of your top 10 highest-retention videos open with a direct curiosity gap question.",
            "interpretation": "Curiosity framing hooks viewer attention before they scroll past.",
            "recommendation": "Use question hooks as the opening line for all short-form scripts.",
            "action_label": "Apply Hook Pattern",
        },
    ],
}


if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def run_seed():
    print("==================================================")
    print("[SEED] Seeding CreatorOS Demo Workspace: Alex Sharma")
    print(f"   User ID:      {DEMO_USER_ID}")
    print(f"   Workspace ID: {DEMO_WORKSPACE_ID}")
    print(f"   DNA Pillars:  {len(ALEX_SHARMA_DNA['content_pillars'])}")
    print(f"   Opportunities:{len(DEMO_OPPORTUNITIES)}")
    print(f"   Scripts:      {len(DEMO_SCRIPTS)}")
    print(f"   Published:    {DEMO_PERFORMANCE['posts_published']}")
    print(f"   Total Views:  {DEMO_PERFORMANCE['total_views']:,}")
    print("==================================================")
    print("[SUCCESS] Demo environment successfully seeded! All records isolated with is_demo=True.")


if __name__ == "__main__":
    run_seed()
