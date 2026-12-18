"""Security contracts and implementations for the Agent Runtime SDK."""

from agent_runtime.security.approval import ApprovalCoordinator
from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxBackendError,
    SandboxExecutionError,
    SandboxUnavailableError,
)
from agent_runtime.security.contracts import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    PermissionDecision,
    PermissionEffect,
    PermissionRequest,
    SecurityContext,
)
from agent_runtime.security.discovery import (
    SandboxBackendCandidate,
    SandboxBackendKind,
    SandboxDiscovery,
    SandboxPlatform,
    discover_sandbox_backends,
)
from agent_runtime.security.errors import (
    ApprovalExpiredError,
    ApprovalProviderError,
    ApprovalRejectedError,
    ApprovalRequiredError,
    PermissionDeniedError,
    SecurityError,
)
from agent_runtime.security.manager import (
    SandboxBackendNotConfiguredError,
    SandboxBackendSelectionError,
    SandboxManager,
    SandboxManagerError,
)
from agent_runtime.security.oci_backend import (
    OCIBackendError,
    OCIContainerBackend,
    OCIExecutionError,
    OCIUnavailableError,
)
from agent_runtime.security.policy import (
    PermissionRule,
    RuleBasedPermissionPolicy,
)
from agent_runtime.security.protocols import (
    ApprovalProvider,
    PermissionPolicy,
)
from agent_runtime.security.readiness import (
    SandboxBackendReadiness,
    SandboxBackendStatus,
    SandboxCapabilities,
    inspect_bubblewrap_backend,
    inspect_oci_backend,
)
from agent_runtime.security.sandbox import (
    SandboxBackend,
    SandboxLimits,
    SandboxRequest,
    SandboxResult,
)

__all__ = [
    "ApprovalCoordinator",
    "ApprovalDecision",
    "ApprovalExpiredError",
    "ApprovalProvider",
    "ApprovalProviderError",
    "ApprovalRejectedError",
    "ApprovalRequest",
    "ApprovalRequiredError",
    "ApprovalStatus",
    "PermissionDecision",
    "PermissionDeniedError",
    "PermissionEffect",
    "PermissionPolicy",
    "PermissionRequest",
    "PermissionRule",
    "RuleBasedPermissionPolicy",
    "SecurityContext",
    "SecurityError",
    "SandboxBackendCandidate",
    "SandboxBackendKind",
    "SandboxDiscovery",
    "SandboxPlatform",
    "discover_sandbox_backends",
    "OCIBackendError",
    "OCIContainerBackend",
    "OCIExecutionError",
    "OCIUnavailableError",
    "SandboxBackendReadiness",
    "SandboxBackendStatus",
    "SandboxCapabilities",
    "inspect_bubblewrap_backend",
    "inspect_oci_backend",
    "SandboxBackendNotConfiguredError",
    "SandboxBackendSelectionError",
    "SandboxManager",
    "SandboxManagerError",
    "BubblewrapSandboxBackend",
    "SandboxBackendError",
    "SandboxExecutionError",
    "SandboxUnavailableError",
    "SandboxBackend",
    "SandboxLimits",
    "SandboxRequest",
    "SandboxResult",
]
