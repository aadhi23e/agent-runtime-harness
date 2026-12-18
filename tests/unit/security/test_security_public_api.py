"""Tests for the security public API."""

import agent_runtime.security as security


def test_public_api_exports_expected_names() -> None:
    expected_names = {
        "ApprovalDecision",
        "ApprovalExpiredError",
        "ApprovalProvider",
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
        "ApprovalCoordinator",
        "ApprovalProviderError",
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
    }

    assert set(security.__all__) == expected_names

    for name in expected_names:
        assert getattr(security, name) is not None
