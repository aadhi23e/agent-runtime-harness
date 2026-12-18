"""Exceptions raised by the security component."""


class SecurityError(Exception):
    """Base exception for security-related failures."""


class PermissionDeniedError(SecurityError):
    """Raised when a policy denies a requested operation."""


class ApprovalRequiredError(SecurityError):
    """Raised when approval is required but cannot be obtained."""


class ApprovalRejectedError(SecurityError):
    """Raised when an approval request is explicitly rejected."""


class ApprovalExpiredError(SecurityError):
    """Raised when an approval request expires before a decision."""


class ApprovalProviderError(SecurityError):
    """Raised when an approval provider fails or returns an invalid response."""
