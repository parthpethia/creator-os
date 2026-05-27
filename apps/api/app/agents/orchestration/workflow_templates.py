"""Sprint 9: Workflow Template System.

Templates declare reusable autonomous workflows. Each template describes:
  - agents involved
  - tool permissions
  - memory scopes
  - approval rules
  - policy budgets
  - review thresholds

They produce `WorkflowTemplateConfig` instances that the runtime consumes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.agents.orchestration.review_loop import ReviewThresholds
from app.agents.policy import WorkflowBudget


@dataclass
class WorkflowTemplateConfig:
    template_id: str
    name: str
    description: str
    agents: list[str]
    tool_permissions: list[str] = field(default_factory=lambda: ["all"])
    memory_categories: list[str] = field(default_factory=lambda: [
        "creator_style",
        "audience",
        "content_patterns",
        "quality_feedback",
        "trends",
        "strategy",
    ])
    approval_required: bool = False
    budget: WorkflowBudget = field(default_factory=WorkflowBudget)
    thresholds: ReviewThresholds = field(default_factory=ReviewThresholds)
    default_context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "description": self.description,
            "agents": self.agents,
            "tool_permissions": self.tool_permissions,
            "memory_categories": self.memory_categories,
            "approval_required": self.approval_required,
            "budget": {
                "max_tokens": self.budget.max_tokens,
                "max_tool_calls": self.budget.max_tool_calls,
                "max_revisions": self.budget.max_revisions,
                "max_cost_usd": self.budget.max_cost_usd,
            },
            "thresholds": {
                "approve_min": self.thresholds.approve_min,
                "revise_min": self.thresholds.revise_min,
                "reject_below": self.thresholds.reject_below,
                "max_revisions": self.thresholds.max_revisions,
            },
            "default_context": self.default_context,
        }


_TEMPLATES: dict[str, WorkflowTemplateConfig] = {
    "viral_content_pipeline": WorkflowTemplateConfig(
        template_id="viral_content_pipeline",
        name="Viral Content Pipeline",
        description="Full pipeline optimized for short-form virality on TikTok/Reels/Shorts.",
        agents=["strategist", "trend_analyst", "scriptwriter", "reviewer", "memory_agent"],
        thresholds=ReviewThresholds(approve_min=0.82, revise_min=0.55, max_revisions=4),
        default_context={"platform": "tiktok", "viral_optimization": True},
    ),
    "trend_research_pipeline": WorkflowTemplateConfig(
        template_id="trend_research_pipeline",
        name="Trend Research Pipeline",
        description="Deep trend discovery and opportunity expansion without content generation.",
        agents=["strategist", "trend_analyst", "memory_agent"],
        thresholds=ReviewThresholds(approve_min=0.7, revise_min=0.5, max_revisions=1),
        default_context={"focus": "trend_intelligence"},
    ),
    "script_optimization_pipeline": WorkflowTemplateConfig(
        template_id="script_optimization_pipeline",
        name="Script Optimization Pipeline",
        description="Iteratively refine an existing script with reviewer-led revisions.",
        agents=["reviewer", "scriptwriter", "memory_agent"],
        thresholds=ReviewThresholds(approve_min=0.85, revise_min=0.6, max_revisions=5),
        budget=WorkflowBudget(max_revisions=5, max_tool_calls=400),
        default_context={"mode": "improve"},
    ),
    "multi_platform_repurposing": WorkflowTemplateConfig(
        template_id="multi_platform_repurposing",
        name="Multi-Platform Repurposing",
        description="Take one piece of content and adapt it for multiple platforms.",
        agents=["strategist", "scriptwriter", "reviewer", "memory_agent"],
        thresholds=ReviewThresholds(approve_min=0.78, revise_min=0.55, max_revisions=3),
        default_context={"platforms": ["tiktok", "shorts", "reels", "long_form"]},
    ),
    "creator_growth_strategy": WorkflowTemplateConfig(
        template_id="creator_growth_strategy",
        name="Creator Growth Strategy",
        description="Strategic growth plan informed by trends, audience, and historical performance.",
        agents=["strategist", "trend_analyst", "memory_agent"],
        approval_required=True,
        thresholds=ReviewThresholds(approve_min=0.75, revise_min=0.55, max_revisions=2),
        default_context={"focus": "growth_strategy"},
    ),
}


def list_templates() -> list[dict[str, Any]]:
    return [tpl.to_dict() for tpl in _TEMPLATES.values()]


def get_template(template_id: str) -> WorkflowTemplateConfig | None:
    return _TEMPLATES.get(template_id)


def register_template(config: WorkflowTemplateConfig) -> None:
    _TEMPLATES[config.template_id] = config
