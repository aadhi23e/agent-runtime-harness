"""Public contracts for security policies and approval workflows."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType


class PermissionEffect(StrEnum):
    """Outcome returned by a permission policy."""

    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


class ApprovalStatus(StrEnum):
    """Final outcome of an approval request."""

    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class SecurityContext:
    """Identity and execution metadata associated with an operation.

    The security component does not generate or own run identifiers.
    The runtime supplies them when it invokes a tool.
    """

    principal_id: str | None = None
    run_id: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("principal_id", self.principal_id),
            ("run_id", self.run_id),
        ):
            if value is not None:
                if not isinstance(value, str):
                    raise TypeError(f"{name} must be a string or None")

                if not value.strip():
                    raise ValueError(f"{name} must not be empty")


@dataclass(frozen=True, slots=True)
class PermissionRequest:
    """A request to authorize execution of a tool call.

    Arguments are copied into a read-only mapping. This is a shallow
    copy: nested argument values are not recursively frozen.
    Policies should avoid mutating any argument values.
    """

    tool_name: str
    tool_call_id: str
    principal_id: str | None = None
    run_id: str | None = None
    arguments: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, value in (
            ("tool_name", self.tool_name),
            ("tool_call_id", self.tool_call_id),
        ):
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string")

            if not value.strip():
                raise ValueError(f"{name} must not be empty")

        for name, value in (
            ("principal_id", self.principal_id),
            ("run_id", self.run_id),
        ):
            if value is not None:
                if not isinstance(value, str):
                    raise TypeError(f"{name} must be a string or None")

                if not value.strip():
                    raise ValueError(f"{name} must not be empty")

        if not isinstance(self.arguments, Mapping):
            raise TypeError("arguments must be a mapping")

        object.__setattr__(
            self,
            "arguments",
            MappingProxyType(dict(self.arguments)),
        )


@dataclass(frozen=True, slots=True)
class PermissionDecision:
    """Policy decision for a permission request."""

    effect: PermissionEffect
    reason: str | None = None
    policy_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.effect, PermissionEffect):
            raise TypeError("effect must be a PermissionEffect")

        for name, value in (
            ("reason", self.reason),
            ("policy_id", self.policy_id),
        ):
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")


@dataclass(frozen=True, slots=True)
class ApprovalRequest:
    """A request submitted to an approval provider."""

    request_id: str
    permission_request: PermissionRequest
    reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str):
            raise TypeError("request_id must be a string")

        if not self.request_id.strip():
            raise ValueError("request_id must not be empty")

        if not isinstance(self.permission_request, PermissionRequest):
            raise TypeError("permission_request must be a PermissionRequest")

        if self.reason is not None and not isinstance(self.reason, str):
            raise TypeError("reason must be a string or None")


@dataclass(frozen=True, slots=True)
class ApprovalDecision:
    """Final decision returned by an approval provider."""

    request_id: str
    status: ApprovalStatus
    approver_id: str | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str):
            raise TypeError("request_id must be a string")

        if not self.request_id.strip():
            raise ValueError("request_id must not be empty")

        if not isinstance(self.status, ApprovalStatus):
            raise TypeError("status must be an ApprovalStatus")

        for name, value in (
            ("approver_id", self.approver_id),
            ("reason", self.reason),
        ):
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")

        if self.approver_id is not None and not self.approver_id.strip():
            raise ValueError("approver_id must not be empty")
