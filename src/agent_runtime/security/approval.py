"""Approval coordination for permission decisions."""

from uuid import uuid4

from agent_runtime.security.contracts import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    PermissionDecision,
    PermissionEffect,
    PermissionRequest,
)
from agent_runtime.security.errors import (
    ApprovalExpiredError,
    ApprovalProviderError,
    ApprovalRejectedError,
    ApprovalRequiredError,
    PermissionDeniedError,
)
from agent_runtime.security.protocols import ApprovalProvider


class ApprovalCoordinator:
    """Resolve permission decisions using an optional approval provider.

    ALLOW decisions require no approval and return None.
    DENY decisions raise PermissionDeniedError.
    REQUIRE_APPROVAL decisions are submitted to the configured provider.

    Only a matching APPROVED response is returned to the caller.
    Every other outcome prevents the caller from proceeding.
    """

    def __init__(self, provider: ApprovalProvider | None = None) -> None:
        if provider is not None and not isinstance(provider, ApprovalProvider):
            raise TypeError("provider must implement ApprovalProvider or be None")

        self._provider = provider

    @property
    def provider(self) -> ApprovalProvider | None:
        """Return the configured approval provider."""

        return self._provider

    async def authorize(
        self,
        permission_request: PermissionRequest,
        permission_decision: PermissionDecision,
    ) -> ApprovalDecision | None:
        """Resolve a permission decision and any required approval.

        Returns:
            The approved ApprovalDecision when approval was required,
            or None when the permission decision was ALLOW.

        Raises:
            PermissionDeniedError: The policy denied the request.
            ApprovalRequiredError: Approval is required but unavailable.
            ApprovalRejectedError: The approval provider rejected the request.
            ApprovalExpiredError: The approval request expired.
            ApprovalProviderError: The provider returned an invalid response
                or failed while processing the request.
        """

        if not isinstance(permission_request, PermissionRequest):
            raise TypeError("permission_request must be a PermissionRequest")

        if not isinstance(permission_decision, PermissionDecision):
            raise TypeError("permission_decision must be a PermissionDecision")

        if permission_decision.effect is PermissionEffect.ALLOW:
            return None

        if permission_decision.effect is PermissionEffect.DENY:
            reason = permission_decision.reason or "Permission denied."
            raise PermissionDeniedError(reason)

        if permission_decision.effect is not PermissionEffect.REQUIRE_APPROVAL:
            raise TypeError("Unsupported permission effect")

        if self._provider is None:
            raise ApprovalRequiredError(
                "Approval is required, but no ApprovalProvider is configured."
            )

        request_id = f"approval_{uuid4().hex}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            permission_request=permission_request,
            reason=permission_decision.reason,
        )

        try:
            approval_decision = await self._provider.request_approval(approval_request)
        except Exception as exc:
            raise ApprovalProviderError(
                f"Approval provider failed for request {request_id}."
            ) from exc

        if not isinstance(approval_decision, ApprovalDecision):
            raise ApprovalProviderError(
                "Approval provider must return an ApprovalDecision."
            )

        if approval_decision.request_id != request_id:
            raise ApprovalProviderError(
                "Approval provider returned a decision for a different request."
            )

        if approval_decision.status is ApprovalStatus.APPROVED:
            return approval_decision

        if approval_decision.status is ApprovalStatus.REJECTED:
            reason = approval_decision.reason or "Approval was rejected."
            raise ApprovalRejectedError(reason)

        if approval_decision.status is ApprovalStatus.EXPIRED:
            reason = approval_decision.reason or "Approval request expired."
            raise ApprovalExpiredError(reason)

        raise ApprovalProviderError(
            "Approval provider returned an unsupported approval status."
        )
