"""Tests for the public Tool Engine API."""

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.tools import (
    RegisteredTool,
    ToolAlreadyRegisteredError,
    ToolArgumentValidationError,
    ToolArgumentValidator,
    ToolError,
    ToolExecutionError,
    ToolExecutionLimits,
    ToolExecutionResult,
    ToolExecutionTimeoutError,
    ToolExecutor,
    ToolNotFoundError,
    ToolOutputLimitError,
    ToolOutputSerializationError,
    ToolRegistrationError,
    ToolRegistry,
    ToolSchemaError,
)


def test_public_api_imports() -> None:
    assert ToolCall is not None
    assert ToolDefinition is not None
    assert RegisteredTool is not None
    assert ToolArgumentValidator is not None
    assert ToolExecutionLimits is not None
    assert ToolExecutionResult is not None
    assert ToolExecutor is not None
    assert ToolRegistry is not None
    assert ToolArgumentValidationError is not None
    assert ToolExecutionError is not None
    assert ToolExecutionTimeoutError is not None
    assert ToolNotFoundError is not None
    assert ToolOutputLimitError is not None
    assert ToolOutputSerializationError is not None
    assert ToolSchemaError is not None

    assert ToolAlreadyRegisteredError is not None
    assert ToolError is not None
    assert ToolRegistrationError is not None
