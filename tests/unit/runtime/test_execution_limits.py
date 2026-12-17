"""Tests for agent execution limits."""

import pytest

from agent_runtime.runtime import (
    AgentRunConfig,
)


def test_max_tool_calls_defaults_to_sixteen() -> None:
    config = AgentRunConfig(model="test-model")
    assert config.max_tool_calls == 16


def test_max_tool_calls_accepts_zero() -> None:
    config = AgentRunConfig(model="test-model", max_tool_calls=0)
    assert config.max_tool_calls == 0


def test_max_tool_calls_rejects_negative_values() -> None:
    from agent_runtime.runtime import AgentConfigurationError

    with pytest.raises(AgentConfigurationError):
        AgentRunConfig(model="test-model", max_tool_calls=-1)


@pytest.mark.parametrize("value", [1.5, "5", True])
def test_max_tool_calls_rejects_non_integer_values(value: object) -> None:
    with pytest.raises(TypeError):
        AgentRunConfig(model="test-model", max_tool_calls=value)  # type: ignore[arg-type]


def test_model_name_is_normalized() -> None:
    config = AgentRunConfig(model="  test-model  ")
    assert config.model == "test-model"


def test_provider_name_is_normalized() -> None:
    config = AgentRunConfig(
        model="test-model",
        provider="  TEST-PROVIDER  ",
    )
    assert config.provider == "test-provider"


def test_provider_can_be_omitted_at_configuration_time() -> None:
    config = AgentRunConfig(model="test-model")
    assert config.provider is None


def test_max_steps_rejects_zero() -> None:
    from agent_runtime.runtime import AgentConfigurationError

    with pytest.raises(AgentConfigurationError):
        AgentRunConfig(model="test-model", max_steps=0)


def test_max_steps_rejects_boolean() -> None:
    with pytest.raises(TypeError):
        AgentRunConfig(model="test-model", max_steps=True)


def test_invalid_generation_configuration_is_rejected() -> None:
    with pytest.raises(TypeError):
        AgentRunConfig(
            model="test-model",
            generation="invalid",  # type: ignore[arg-type]
        )


def test_invalid_reasoning_configuration_is_rejected() -> None:
    with pytest.raises(TypeError):
        AgentRunConfig(
            model="test-model",
            reasoning="invalid",  # type: ignore[arg-type]
        )
