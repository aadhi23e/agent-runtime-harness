"""Tests for Tool Executor security enforcement."""

from collections.abc import Mapping

import pytest

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.security import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    PermissionDecision,
    PermissionEffect,
    SecurityContext,
)
from agent_runtime.tools import ToolExecutor, ToolRegistry


class StubPermissionPolicy:
    """Return a configured permission decision and record requests."""

    def __init__(self, decision: PermissionDecision) -> None:
        self.decision = decision
        self.requests = []

    async def evaluate(self, request):
        self.requests.append(request)
        return self.decision


class StubApprovalProvider:
    """Return a configured approval decision."""

    def __init__(self, status: ApprovalStatus) -> None:
        self.status = status
        self.requests: list[ApprovalRequest] = []

    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        self.requests.append(request)
        return ApprovalDecision(
            request_id=request.request_id,
            status=self.status,
            approver_id="test-approver",
        )


def make_registry(function: object) -> ToolRegistry:
    """Create a registry containing a simple search tool."""

    registry = ToolRegistry()
    registry.register(
        definition=ToolDefinition(
            name="search_web",
            description="Search the web.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        ),
        function=function,
    )
    return registry


def make_tool_call(
    arguments: Mapping[str, object] | None = None,
) -> ToolCall:
    return ToolCall(
        id="call-security-001",
        name="search_web",
        arguments=dict(arguments or {"query": "AI agents"}),
    )


@pytest.mark.asyncio
async def test_execution_without_policy_preserves_legacy_behavior() -> None:
    registry = make_registry(lambda query: f"Found results for: {query}")
    executor = ToolExecutor(registry)

    result = await executor.execute(make_tool_call())

    assert result.success is True
    assert result.result == "Found results for: AI agents"


@pytest.mark.asyncio
async def test_allowed_tool_is_invoked() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return f"Results for {query}"

    policy = StubPermissionPolicy(
        PermissionDecision(
            effect=PermissionEffect.ALLOW,
            reason="Allowed for testing.",
            policy_id="test-allow",
        )
    )

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=policy,
    )

    result = await executor.execute(make_tool_call())

    assert result.success is True
    assert result.result == "Results for AI agents"
    assert invoked is True
    assert len(policy.requests) == 1


@pytest.mark.asyncio
async def test_denied_tool_is_not_invoked() -> None:
    invoked = False

    def dangerous_search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return "Executed"

    policy = StubPermissionPolicy(
        PermissionDecision(
            effect=PermissionEffect.DENY,
            reason="Not permitted.",
            policy_id="test-deny",
        )
    )

    executor = ToolExecutor(
        make_registry(dangerous_search),
        permission_policy=policy,
    )

    result = await executor.execute(make_tool_call())

    assert result.success is False
    assert result.error_type == "PermissionDeniedError"
    assert "Not permitted." in (result.error_message or "")
    assert invoked is False


@pytest.mark.asyncio
async def test_policy_receives_validated_arguments() -> None:
    policy = StubPermissionPolicy(PermissionDecision(effect=PermissionEffect.ALLOW))

    executor = ToolExecutor(
        make_registry(lambda query: query),
        permission_policy=policy,
    )

    result = await executor.execute(make_tool_call())

    assert result.success is True
    assert len(policy.requests) == 1
    assert dict(policy.requests[0].arguments) == {
        "query": "AI agents",
    }


@pytest.mark.asyncio
async def test_policy_receives_security_context() -> None:
    policy = StubPermissionPolicy(PermissionDecision(effect=PermissionEffect.ALLOW))

    executor = ToolExecutor(
        make_registry(lambda query: query),
        permission_policy=policy,
    )

    context = SecurityContext(
        principal_id="user-123",
        run_id="run-123",
    )

    result = await executor.execute(
        make_tool_call(),
        security_context=context,
    )

    assert result.success is True
    assert len(policy.requests) == 1

    request = policy.requests[0]
    assert request.principal_id == "user-123"
    assert request.run_id == "run-123"


@pytest.mark.asyncio
async def test_approval_granted_allows_tool_execution() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return f"Results for {query}"

    policy = StubPermissionPolicy(
        PermissionDecision(
            effect=PermissionEffect.REQUIRE_APPROVAL,
            reason="Approval required.",
            policy_id="test-approval",
        )
    )
    provider = StubApprovalProvider(ApprovalStatus.APPROVED)

    from agent_runtime.security import ApprovalCoordinator

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=policy,
        approval_coordinator=ApprovalCoordinator(provider),
    )

    result = await executor.execute(make_tool_call())

    assert result.success is True
    assert invoked is True
    assert len(provider.requests) == 1


@pytest.mark.asyncio
async def test_rejected_approval_does_not_invoke_tool() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return "Executed"

    policy = StubPermissionPolicy(
        PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL)
    )
    provider = StubApprovalProvider(ApprovalStatus.REJECTED)

    from agent_runtime.security import ApprovalCoordinator

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=policy,
        approval_coordinator=ApprovalCoordinator(provider),
    )

    result = await executor.execute(make_tool_call())

    assert result.success is False
    assert result.error_type == "ApprovalRejectedError"
    assert invoked is False


@pytest.mark.asyncio
async def test_expired_approval_does_not_invoke_tool() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return "Executed"

    policy = StubPermissionPolicy(
        PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL)
    )
    provider = StubApprovalProvider(ApprovalStatus.EXPIRED)

    from agent_runtime.security import ApprovalCoordinator

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=policy,
        approval_coordinator=ApprovalCoordinator(provider),
    )

    result = await executor.execute(make_tool_call())

    assert result.success is False
    assert result.error_type == "ApprovalExpiredError"
    assert invoked is False


@pytest.mark.asyncio
async def test_missing_approval_provider_fails_closed() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return "Executed"

    policy = StubPermissionPolicy(
        PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL)
    )

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=policy,
    )

    result = await executor.execute(make_tool_call())

    assert result.success is False
    assert result.error_type == "ApprovalRequiredError"
    assert invoked is False


@pytest.mark.asyncio
async def test_invalid_policy_response_fails_closed() -> None:
    invoked = False

    def search(query: str) -> str:
        nonlocal invoked
        invoked = True
        return "Executed"

    class InvalidPolicy:
        async def evaluate(self, request):
            return "allow"

    executor = ToolExecutor(
        make_registry(search),
        permission_policy=InvalidPolicy(),
    )

    result = await executor.execute(make_tool_call())

    assert result.success is False
    assert result.error_type == "TypeError"
    assert invoked is False


def test_approval_coordinator_requires_permission_policy() -> None:
    from agent_runtime.security import ApprovalCoordinator

    with pytest.raises(ValueError, match="permission_policy"):
        ToolExecutor(
            make_registry(lambda query: query),
            approval_coordinator=ApprovalCoordinator(),
        )
