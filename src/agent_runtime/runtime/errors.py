"""Exceptions raised by the agent runtime."""


class AgentRuntimeError(Exception):
    """Base exception for agent runtime failures."""


class AgentConfigurationError(AgentRuntimeError):
    """Raised when agent configuration is invalid."""


class AgentExecutionError(AgentRuntimeError):
    """Raised when agent execution fails."""


class AgentModelExecutionError(AgentExecutionError):
    """Raised when a model adapter fails during generation."""


class AgentStepLimitExceededError(AgentExecutionError):
    """Raised when the agent exceeds its configured step limit."""
