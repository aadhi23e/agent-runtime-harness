"""Exceptions raised by the context package."""


class ContextError(Exception):
    """Base exception for context-related errors."""


class ContextBudgetExceededError(ContextError):
    """Raised when required context cannot fit within the token budget."""
