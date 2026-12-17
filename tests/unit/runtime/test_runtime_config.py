"""Tests for Agent Runtime configuration."""

import pytest

from agent_runtime.models import GenerationConfig, ReasoningConfig
from agent_runtime.runtime import (
    AgentConfigurationError,
    AgentRunConfig,
)


def test_default_run_config() -> None:
    config = AgentRunConfig(model="llama3.2:3b")

    assert config.model == "llama3.2:3b"
    assert config.max_steps == 8
    assert isinstance(config.generation, GenerationConfig)
    assert isinstance(config.reasoning, ReasoningConfig)


def test_custom_run_config() -> None:
    generation = GenerationConfig(
        temperature=0.4,
        max_output_tokens=512,
    )
    reasoning = ReasoningConfig(
        enabled=True,
        include_summary=True,
    )

    config = AgentRunConfig(
        model="qwen3:4b",
        max_steps=12,
        generation=generation,
        reasoning=reasoning,
    )

    assert config.model == "qwen3:4b"
    assert config.max_steps == 12
    assert config.generation == generation
    assert config.reasoning == reasoning


@pytest.mark.parametrize(
    "model",
    ["", " ", None, 123],
)
def test_invalid_model(model: object) -> None:
    with pytest.raises(AgentConfigurationError, match="model"):
        AgentRunConfig(model=model)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "max_steps",
    [0, -1],
)
def test_non_positive_max_steps(max_steps: int) -> None:
    with pytest.raises(AgentConfigurationError, match="max_steps"):
        AgentRunConfig(
            model="llama3.2:3b",
            max_steps=max_steps,
        )


@pytest.mark.parametrize(
    "max_steps",
    [1.5, "8", True, None],
)
def test_invalid_max_steps_type(max_steps: object) -> None:
    with pytest.raises(TypeError, match="max_steps"):
        AgentRunConfig(
            model="llama3.2:3b",
            max_steps=max_steps,  # type: ignore[arg-type]
        )


def test_invalid_generation_config() -> None:
    with pytest.raises(TypeError, match="GenerationConfig"):
        AgentRunConfig(
            model="llama3.2:3b",
            generation=None,  # type: ignore[arg-type]
        )


def test_invalid_reasoning_config() -> None:
    with pytest.raises(TypeError, match="ReasoningConfig"):
        AgentRunConfig(
            model="llama3.2:3b",
            reasoning=None,  # type: ignore[arg-type]
        )


def test_run_config_is_immutable() -> None:
    config = AgentRunConfig(model="llama3.2:3b")

    with pytest.raises(AttributeError):
        config.max_steps = 10  # type: ignore[misc]
