"""Exceptions raised by the Agent Runtime."""


class AgentRuntimeError(Exception):
    """Base exception for Agent Runtime errors."""


class AgentConfigurationError(AgentRuntimeError):
    """Raised when runtime configuration is invalid."""


class AgentExecutionError(AgentRuntimeError):
    """Raised when an agent run cannot complete normally."""


class AgentStepLimitExceededError(AgentExecutionError):
    """Raised when an agent exceeds its configured execution step limit."""
