"""Tests for the agent registry."""

import pytest

from agent_runtime.multi_agent.contracts import AgentDefinition
from agent_runtime.multi_agent.errors import (
    AgentNotFoundError,
    AgentRegistrationError,
)
from agent_runtime.multi_agent.registry import AgentRegistry
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.executor import AgentExecutor


@pytest.fixture
def agent_definition() -> AgentDefinition:
    executor = object.__new__(AgentExecutor)

    return AgentDefinition(
        name="researcher",
        executor=executor,
        config=AgentRunConfig(model="test-model", provider="test-provider"),
        description="Research agent",
    )


def test_register_and_get_agent(agent_definition: AgentDefinition) -> None:
    registry = AgentRegistry()

    registry.register(agent_definition)

    assert registry.get("researcher") is agent_definition
    assert len(registry) == 1
    assert "researcher" in registry


def test_register_rejects_invalid_definition() -> None:
    registry = AgentRegistry()

    with pytest.raises(TypeError, match="AgentDefinition"):
        registry.register(None)  # type: ignore[arg-type]


def test_register_rejects_duplicate_name(
    agent_definition: AgentDefinition,
) -> None:
    registry = AgentRegistry()
    registry.register(agent_definition)

    with pytest.raises(AgentRegistrationError, match="already registered"):
        registry.register(agent_definition)


def test_get_unknown_agent_raises_error() -> None:
    registry = AgentRegistry()

    with pytest.raises(AgentNotFoundError, match="not registered"):
        registry.get("unknown")


def test_unregister_returns_removed_agent(
    agent_definition: AgentDefinition,
) -> None:
    registry = AgentRegistry()
    registry.register(agent_definition)

    removed = registry.unregister("researcher")

    assert removed is agent_definition
    assert len(registry) == 0
    assert "researcher" not in registry


def test_unregister_unknown_agent_raises_error() -> None:
    registry = AgentRegistry()

    with pytest.raises(AgentNotFoundError, match="not registered"):
        registry.unregister("unknown")


def test_agents_returns_read_only_snapshot(
    agent_definition: AgentDefinition,
) -> None:
    registry = AgentRegistry()
    registry.register(agent_definition)

    snapshot = registry.agents

    with pytest.raises(TypeError):
        snapshot["other"] = agent_definition  # type: ignore[index]

    registry.unregister("researcher")

    assert "researcher" in snapshot
    assert "researcher" not in registry.agents


def test_registry_starts_empty() -> None:
    registry = AgentRegistry()

    assert len(registry) == 0
    assert dict(registry.agents) == {}
