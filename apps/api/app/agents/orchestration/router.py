from app.agents.base.agent import BaseAgent


class AgentRouter:
    """Routes task agent_type to the correct agent instance."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent_type: str, agent: BaseAgent) -> None:
        self._agents[agent_type] = agent

    def resolve(self, agent_type: str) -> BaseAgent:
        agent = self._agents.get(agent_type)
        if not agent:
            raise ValueError(f"No agent registered for type: {agent_type}")
        return agent

    def list_agents(self) -> list[str]:
        return list(self._agents.keys())
