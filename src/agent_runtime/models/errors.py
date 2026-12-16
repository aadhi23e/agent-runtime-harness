"""Normalized errors for model providers."""


class ModelError(Exception):
    """Base exception for model-related errors."""


class ModelConnectionError(ModelError):
    """Raised when a provider cannot be reached."""


class ModelTimeoutError(ModelError):
    """Raised when a provider request times out."""


class ModelRequestError(ModelError):
    """Raised when a provider rejects a model request."""


class ModelResponseError(ModelError):
    """Raised when a provider returns an invalid response."""


class ModelNotFoundError(ModelError):
    """Raised when the requested model is unavailable."""
