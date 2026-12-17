"""Exceptions raised by the agent runtime."""


class AgentRuntimeError(Exception):
    """Base exception for agent runtime failures."""


class AgentConfigurationError(AgentRuntimeError):
    """Raised when agent configuration is invalid."""


class AgentExecutionError(AgentRuntimeError):
    """Raised when agent execution fails."""


class AgentModelExecutionError(AgentExecutionError):
    """Raised when a model adapter fails during generation."""


class AgentToolExecutionError(AgentExecutionError):
    """Raised when the tool engine itself fails unexpectedly."""


class AgentStepLimitExceededError(AgentExecutionError):
    """Raised when the agent exceeds its configured step limit."""


class AgentToolCallLimitExceededError(AgentExecutionError):
    """Raised when the agent exceeds its configured tool-call limit."""


class AgentSessionNotFoundError(AgentExecutionError):
    """Raised when an execution references a session that does not exist."""


class AgentMemoryPersistenceError(AgentExecutionError):
    """Raised when the runtime cannot load or persist session data."""
