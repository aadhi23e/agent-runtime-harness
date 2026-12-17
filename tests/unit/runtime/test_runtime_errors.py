"""Tests for Agent Runtime exception hierarchy."""

from agent_runtime.runtime import (
    AgentConfigurationError,
    AgentExecutionError,
    AgentRuntimeError,
    AgentStepLimitExceededError,
)


def test_runtime_error_hierarchy() -> None:
    assert issubclass(AgentConfigurationError, AgentRuntimeError)
    assert issubclass(AgentExecutionError, AgentRuntimeError)
    assert issubclass(AgentStepLimitExceededError, AgentExecutionError)


def test_runtime_errors_can_be_raised() -> None:
    error = AgentConfigurationError("Invalid model configuration")

    assert isinstance(error, AgentRuntimeError)
    assert str(error) == "Invalid model configuration"
