"""Exceptions raised by multi-agent orchestration."""


class MultiAgentError(Exception):
    """Base exception for multi-agent operations."""


class AgentRegistrationError(MultiAgentError):
    """Raised when an agent cannot be registered."""


class AgentNotFoundError(MultiAgentError):
    """Raised when a requested agent is not registered."""


class AgentDelegationError(MultiAgentError):
    """Raised when agent delegation fails."""


class DelegationLimitExceededError(AgentDelegationError):
    """Raised when the delegation limit is exceeded."""
