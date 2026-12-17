"""Tests for approval coordination."""

from dataclasses import dataclass

import pytest

from agent_runtime.security import (
    ApprovalCoordinator,
    ApprovalDecision,
    ApprovalExpiredError,
    ApprovalProvider,
    ApprovalProviderError,
    ApprovalRejectedError,
    ApprovalRequest,
    ApprovalRequiredError,
    ApprovalStatus,
    PermissionDecision,
    PermissionDeniedError,
    PermissionEffect,
    PermissionRequest,
)


@dataclass
class FakeApprovalProvider:
    status: ApprovalStatus = ApprovalStatus.APPROVED
    reason: str | None = None

    received_request: ApprovalRequest | None = None

    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        self.received_request = request

        return ApprovalDecision(
            request_id=request.request_id,
            status=self.status,
            approver_id="approver-1",
            reason=self.reason,
        )


class MismatchedApprovalProvider:
    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        return ApprovalDecision(
            request_id="different-request",
            status=ApprovalStatus.APPROVED,
        )


class InvalidApprovalProvider:
    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        return "approved"  # type: ignore[return-value]


class FailingApprovalProvider:
    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        raise RuntimeError("Approval service unavailable")


@pytest.fixture
def permission_request() -> PermissionRequest:
    return PermissionRequest(
        tool_name="delete_file",
        tool_call_id="call-1",
        principal_id="user-1",
        run_id="run-1",
        arguments={"path": "/tmp/example.txt"},
    )


@pytest.mark.asyncio
async def test_allow_does_not_request_approval(
    permission_request: PermissionRequest,
) -> None:
    provider = FakeApprovalProvider()
    coordinator = ApprovalCoordinator(provider)

    result = await coordinator.authorize(
        permission_request,
        PermissionDecision(effect=PermissionEffect.ALLOW),
    )

    assert result is None
    assert provider.received_request is None


@pytest.mark.asyncio
async def test_deny_raises_permission_denied(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator()

    with pytest.raises(PermissionDeniedError, match="Not permitted"):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(
                effect=PermissionEffect.DENY,
                reason="Not permitted",
            ),
        )


@pytest.mark.asyncio
async def test_require_approval_returns_approved_decision(
    permission_request: PermissionRequest,
) -> None:
    provider = FakeApprovalProvider()
    coordinator = ApprovalCoordinator(provider)

    result = await coordinator.authorize(
        permission_request,
        PermissionDecision(
            effect=PermissionEffect.REQUIRE_APPROVAL,
            reason="Destructive operation",
        ),
    )

    assert result is not None
    assert result.status is ApprovalStatus.APPROVED
    assert result.approver_id == "approver-1"

    assert provider.received_request is not None
    assert provider.received_request.permission_request is permission_request
    assert provider.received_request.reason == "Destructive operation"
    assert provider.received_request.request_id.startswith("approval_")


@pytest.mark.asyncio
async def test_approval_request_ids_are_unique(
    permission_request: PermissionRequest,
) -> None:
    provider = FakeApprovalProvider()
    coordinator = ApprovalCoordinator(provider)
    decision = PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL)

    await coordinator.authorize(permission_request, decision)
    first_request = provider.received_request

    await coordinator.authorize(permission_request, decision)
    second_request = provider.received_request

    assert first_request is not None
    assert second_request is not None
    assert first_request.request_id != second_request.request_id


@pytest.mark.asyncio
async def test_missing_provider_fails_closed(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator()

    with pytest.raises(ApprovalRequiredError, match="no ApprovalProvider"):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )


@pytest.mark.asyncio
async def test_rejected_approval_raises_error(
    permission_request: PermissionRequest,
) -> None:
    provider = FakeApprovalProvider(
        status=ApprovalStatus.REJECTED,
        reason="Approver rejected the operation",
    )
    coordinator = ApprovalCoordinator(provider)

    with pytest.raises(
        ApprovalRejectedError,
        match="Approver rejected the operation",
    ):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )


@pytest.mark.asyncio
async def test_expired_approval_raises_error(
    permission_request: PermissionRequest,
) -> None:
    provider = FakeApprovalProvider(
        status=ApprovalStatus.EXPIRED,
        reason="Approval window elapsed",
    )
    coordinator = ApprovalCoordinator(provider)

    with pytest.raises(ApprovalExpiredError, match="Approval window elapsed"):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )


@pytest.mark.asyncio
async def test_mismatched_request_id_fails_closed(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator(MismatchedApprovalProvider())

    with pytest.raises(
        ApprovalProviderError,
        match="different request",
    ):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )


@pytest.mark.asyncio
async def test_invalid_provider_response_fails_closed(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator(InvalidApprovalProvider())

    with pytest.raises(
        ApprovalProviderError,
        match="must return an ApprovalDecision",
    ):
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )


@pytest.mark.asyncio
async def test_provider_exception_is_wrapped(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator(FailingApprovalProvider())

    with pytest.raises(
        ApprovalProviderError,
        match="Approval provider failed",
    ) as exc_info:
        await coordinator.authorize(
            permission_request,
            PermissionDecision(effect=PermissionEffect.REQUIRE_APPROVAL),
        )

    assert isinstance(exc_info.value.__cause__, RuntimeError)


def test_coordinator_accepts_approval_provider_protocol() -> None:
    provider = FakeApprovalProvider()

    assert isinstance(provider, ApprovalProvider)
    assert ApprovalCoordinator(provider).provider is provider


def test_coordinator_rejects_invalid_provider() -> None:
    with pytest.raises(TypeError, match="ApprovalProvider"):
        ApprovalCoordinator("not-a-provider")  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_authorize_rejects_invalid_permission_request() -> None:
    coordinator = ApprovalCoordinator()

    with pytest.raises(TypeError, match="PermissionRequest"):
        await coordinator.authorize(
            "invalid",  # type: ignore[arg-type]
            PermissionDecision(effect=PermissionEffect.ALLOW),
        )


@pytest.mark.asyncio
async def test_authorize_rejects_invalid_permission_decision(
    permission_request: PermissionRequest,
) -> None:
    coordinator = ApprovalCoordinator()

    with pytest.raises(TypeError, match="PermissionDecision"):
        await coordinator.authorize(
            permission_request,
            "invalid",  # type: ignore[arg-type]
        )
