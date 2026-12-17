"""Tests for Tool Execution Engine errors."""

from agent_runtime.tools import (
    ToolAlreadyRegisteredError,
    ToolError,
    ToolExecutionError,
    ToolExecutionTimeoutError,
    ToolNotFoundError,
    ToolOutputLimitError,
    ToolOutputSerializationError,
    ToolRegistrationError,
)


def test_tool_errors_share_base_exception() -> None:
    assert issubclass(ToolRegistrationError, ToolError)
    assert issubclass(ToolNotFoundError, ToolError)


def test_duplicate_registration_error_inheritance() -> None:
    assert issubclass(ToolAlreadyRegisteredError, ToolRegistrationError)


def test_execution_errors_inherit_from_tool_error() -> None:
    assert issubclass(ToolExecutionError, ToolError)
    assert issubclass(ToolExecutionTimeoutError, ToolExecutionError)
    assert issubclass(ToolOutputLimitError, ToolExecutionError)
    assert issubclass(ToolOutputSerializationError, ToolExecutionError)
