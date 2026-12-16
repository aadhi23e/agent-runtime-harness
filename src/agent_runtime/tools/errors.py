"""Errors raised by the Tool Execution Engine."""


class ToolError(Exception):
    """Base exception for tool-related errors."""


class ToolRegistrationError(ToolError):
    """Raised when a tool cannot be registered."""


class ToolAlreadyRegisteredError(ToolRegistrationError):
    """Raised when a tool name is already registered."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool is not registered."""
