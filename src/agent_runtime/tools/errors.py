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
