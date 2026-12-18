"""Tests for security exception hierarchy."""

from agent_runtime.security import (
    ApprovalExpiredError,
    ApprovalRejectedError,
    ApprovalRequiredError,
    PermissionDeniedError,
    SecurityError,
)


def test_security_errors_inherit_from_base_error() -> None:
    errors = (
        PermissionDeniedError,
        ApprovalRequiredError,
        ApprovalRejectedError,
        ApprovalExpiredError,
    )

    for error_type in errors:
        assert issubclass(error_type, SecurityError)
        assert issubclass(error_type, Exception)


def test_security_error_can_be_raised_and_caught() -> None:
    try:
        raise PermissionDeniedError("Tool execution denied")
    except SecurityError as error:
        assert str(error) == "Tool execution denied"
    else:
        raise AssertionError("Expected SecurityError")
