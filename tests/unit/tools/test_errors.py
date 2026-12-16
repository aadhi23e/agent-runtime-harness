"""Tests for Tool Execution Engine errors."""

from agent_runtime.tools import (
    ToolAlreadyRegisteredError,
    ToolError,
    ToolNotFoundError,
    ToolRegistrationError,
)


def test_tool_errors_share_base_exception() -> None:
    assert issubclass(ToolRegistrationError, ToolError)
    assert issubclass(ToolNotFoundError, ToolError)


def test_duplicate_registration_error_inheritance() -> None:
    assert issubclass(ToolAlreadyRegisteredError, ToolRegistrationError)
