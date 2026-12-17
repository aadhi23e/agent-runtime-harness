"""Exceptions raised by the Tool Engine."""


class ToolError(Exception):
    """Base exception for Tool Engine errors."""


class ToolRegistrationError(ToolError):
    """Raised when a tool cannot be registered."""


class ToolAlreadyRegisteredError(ToolRegistrationError):
    """Raised when a tool name is already registered."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool does not exist."""


class ToolSchemaError(ToolRegistrationError):
    """Raised when a tool's parameter schema is invalid."""


class ToolArgumentValidationError(ToolError):
    """Raised when tool arguments do not match the parameter schema."""


class ToolExecutionError(ToolError):
    """Base exception for tool execution failures."""


class ToolExecutionTimeoutError(ToolExecutionError):
    """Raised when a tool exceeds its execution timeout."""


class ToolOutputLimitError(ToolExecutionError):
    """Raised when a tool result exceeds the configured output limit."""


class ToolOutputSerializationError(ToolExecutionError):
    """Raised when a tool result cannot be serialized as JSON."""
