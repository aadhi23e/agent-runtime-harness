"""Tests for security contracts."""

from dataclasses import FrozenInstanceError

import pytest

from agent_runtime.security import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    PermissionDecision,
    PermissionEffect,
    PermissionRequest,
    SecurityContext,
)


def test_security_context_accepts_optional_identity() -> None:
    context = SecurityContext(principal_id="user-1", run_id="run-1")

    assert context.principal_id == "user-1"
    assert context.run_id == "run-1"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("principal_id", ""),
        ("run_id", "  "),
    ],
)
def test_security_context_rejects_empty_identifiers(
    field: str,
    value: str,
) -> None:
    with pytest.raises(ValueError):
        SecurityContext(**{field: value})


def test_permission_request_copies_arguments() -> None:
    original = {"query": "hello"}
    request = PermissionRequest(
        tool_name="search",
        tool_call_id="call-1",
        arguments=original,
    )

    original["query"] = "changed"

    assert request.arguments["query"] == "hello"


def test_permission_request_arguments_are_read_only() -> None:
    request = PermissionRequest(
        tool_name="search",
        tool_call_id="call-1",
        arguments={"query": "hello"},
    )

    with pytest.raises(TypeError):
        request.arguments["query"] = "changed"  # type: ignore[index]


def test_permission_request_rejects_invalid_arguments() -> None:
    with pytest.raises(TypeError, match="arguments must be a mapping"):
        PermissionRequest(
            tool_name="search",
            tool_call_id="call-1",
            arguments=[],  # type: ignore[arg-type]
        )


def test_permission_request_rejects_empty_tool_name() -> None:
    with pytest.raises(ValueError, match="tool_name must not be empty"):
        PermissionRequest(tool_name=" ", tool_call_id="call-1")


def test_permission_decision_accepts_all_effects() -> None:
    for effect in PermissionEffect:
        decision = PermissionDecision(effect=effect)
        assert decision.effect is effect


def test_permission_decision_rejects_invalid_effect() -> None:
    with pytest.raises(TypeError, match="PermissionEffect"):
        PermissionDecision(effect="allow")  # type: ignore[arg-type]


def test_approval_request_requires_permission_request() -> None:
    permission_request = PermissionRequest(
        tool_name="delete_file",
        tool_call_id="call-2",
    )
    request = ApprovalRequest(
        request_id="approval-1",
        permission_request=permission_request,
        reason="Destructive operation",
    )

    assert request.permission_request is permission_request
    assert request.request_id == "approval-1"


def test_approval_request_rejects_empty_request_id() -> None:
    permission_request = PermissionRequest(
        tool_name="delete_file",
        tool_call_id="call-2",
    )

    with pytest.raises(ValueError, match="request_id must not be empty"):
        ApprovalRequest(
            request_id=" ",
            permission_request=permission_request,
        )


def test_approval_decision_accepts_final_statuses() -> None:
    for status in ApprovalStatus:
        decision = ApprovalDecision(
            request_id="approval-1",
            status=status,
        )
        assert decision.status is status


def test_approval_decision_rejects_invalid_status() -> None:
    with pytest.raises(TypeError, match="ApprovalStatus"):
        ApprovalDecision(
            request_id="approval-1",
            status="approved",  # type: ignore[arg-type]
        )


def test_contracts_are_frozen() -> None:
    context = SecurityContext(principal_id="user-1")

    with pytest.raises(FrozenInstanceError):
        context.principal_id = "user-2"  # type: ignore[misc]
