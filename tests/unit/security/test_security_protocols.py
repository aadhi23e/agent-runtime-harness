"""Tests for security protocols."""

from agent_runtime.security import (
    ApprovalDecision,
    ApprovalProvider,
    ApprovalRequest,
    ApprovalStatus,
    PermissionDecision,
    PermissionEffect,
    PermissionPolicy,
    PermissionRequest,
)


class AllowAllPolicy:
    async def evaluate(
        self,
        request: PermissionRequest,
    ) -> PermissionDecision:
        return PermissionDecision(effect=PermissionEffect.ALLOW)


class TestApprovalProvider:
    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        return ApprovalDecision(
            request_id=request.request_id,
            status=ApprovalStatus.APPROVED,
        )


def test_permission_policy_protocol_is_runtime_checkable() -> None:
    assert isinstance(AllowAllPolicy(), PermissionPolicy)


def test_approval_provider_protocol_is_runtime_checkable() -> None:
    assert isinstance(TestApprovalProvider(), ApprovalProvider)
