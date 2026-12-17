"""Protocols for security policy evaluation and approval handling."""

from typing import Protocol, runtime_checkable

from agent_runtime.security.contracts import (
    ApprovalDecision,
    ApprovalRequest,
    PermissionDecision,
    PermissionRequest,
)


@runtime_checkable
class PermissionPolicy(Protocol):
    """Evaluates whether a tool operation is permitted."""

    async def evaluate(
        self,
        request: PermissionRequest,
    ) -> PermissionDecision:
        """Return the authorization decision for a request."""
        ...


@runtime_checkable
class ApprovalProvider(Protocol):
    """Obtains an approval decision for a permission request."""

    async def request_approval(
        self,
        request: ApprovalRequest,
    ) -> ApprovalDecision:
        """Submit an approval request and return its final decision."""
        ...
