"""Sprint 9: Model Router with provider abstraction.

Agents should never hardcode a provider. They request a model via
`ModelRouter.route(task_type, complexity, latency_budget)` and receive a
`ModelHandle` that abstracts the underlying API call.
"""

from app.agents.models.router import (
    ModelRouter,
    ModelHandle,
    ModelCapability,
    ModelDescriptor,
    get_model_router,
)
from app.agents.models.providers import (
    ModelProvider,
    OpenAIProvider,
    AnthropicProvider,
    GoogleProvider,
    MockProvider,
)

__all__ = [
    "ModelRouter",
    "ModelHandle",
    "ModelCapability",
    "ModelDescriptor",
    "ModelProvider",
    "OpenAIProvider",
    "AnthropicProvider",
    "GoogleProvider",
    "MockProvider",
    "get_model_router",
]
