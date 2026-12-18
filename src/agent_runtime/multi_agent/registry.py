"""Registry for explicitly configured agents."""

from collections.abc import Mapping
from types import MappingProxyType

from agent_runtime.multi_agent.contracts import AgentDefinition
from agent_runtime.multi_agent.errors import (
    AgentNotFoundError,
    AgentRegistrationError,
)


class AgentRegistry:
    """Store and retrieve registered agent definitions."""

    def __init__(self) -> None:
        self._agents: dict[str, AgentDefinition] = {}

    def register(self, agent: AgentDefinition) -> None:
        """Register an agent definition."""

        if not isinstance(agent, AgentDefinition):
            raise TypeError("agent must be an AgentDefinition")

        if agent.name in self._agents:
            raise AgentRegistrationError(f"Agent '{agent.name}' is already registered.")

        self._agents[agent.name] = agent

    def get(self, name: str) -> AgentDefinition:
        """Retrieve a registered agent."""

        try:
            return self._agents[name]
        except KeyError as exc:
            raise AgentNotFoundError(f"Agent '{name}' is not registered.") from exc

    def unregister(self, name: str) -> AgentDefinition:
        """Remove a registered agent."""

        try:
            return self._agents.pop(name)
        except KeyError as exc:
            raise AgentNotFoundError(f"Agent '{name}' is not registered.") from exc

    @property
    def agents(self) -> Mapping[str, AgentDefinition]:
        """Return a read-only snapshot of registered agents."""
        return MappingProxyType(dict(self._agents))

    def __contains__(self, name: object) -> bool:
        return name in self._agents

    def __len__(self) -> int:
        return len(self._agents)
