"""Runtime readiness and capability reporting for sandbox backends."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxUnavailableError,
)
from agent_runtime.security.discovery import SandboxBackendKind
from agent_runtime.security.oci_backend import (
    OCIContainerBackend,
    OCIUnavailableError,
)


class SandboxBackendStatus(StrEnum):
    """Operational readiness state of a sandbox backend."""

    READY = "ready"
    UNAVAILABLE = "unavailable"
    NOT_CONFIGURED = "not_configured"
    NOT_IMPLEMENTED = "not_implemented"
    NOT_DETECTED = "not_detected"


@dataclass(frozen=True, slots=True)
class SandboxCapabilities:
    """Security and resource-control capabilities supported by a backend."""

    filesystem_isolation: bool = False
    network_isolation: bool = False
    execution_timeout: bool = False
    bounded_output: bool = False
    memory_limit: bool = False
    cpu_quota: bool = False
    cpu_time_limit: bool = False
    non_root_execution: bool = False


@dataclass(frozen=True, slots=True)
class SandboxBackendReadiness:
    """Readiness and capability report for one sandbox backend."""

    kind: SandboxBackendKind
    status: SandboxBackendStatus
    executable_path: Path | None
    capabilities: SandboxCapabilities
    message: str | None = None

    @property
    def ready(self) -> bool:
        """Whether the backend passed its runtime readiness checks."""
        return self.status == SandboxBackendStatus.READY


_BUBBLEWRAP_CAPABILITIES = SandboxCapabilities(
    filesystem_isolation=True,
    network_isolation=True,
    execution_timeout=True,
    bounded_output=True,
)

_OCI_CAPABILITIES = SandboxCapabilities(
    filesystem_isolation=True,
    network_isolation=True,
    execution_timeout=True,
    bounded_output=True,
    memory_limit=True,
    cpu_quota=True,
)


async def inspect_bubblewrap_backend(
    backend: BubblewrapSandboxBackend | None = None,
) -> SandboxBackendReadiness:
    """Check Bubblewrap executable availability and namespace functionality."""
    selected_backend = backend or BubblewrapSandboxBackend()

    if sys.platform != "linux":
        return SandboxBackendReadiness(
            kind=SandboxBackendKind.BUBBLEWRAP,
            status=SandboxBackendStatus.NOT_IMPLEMENTED,
            executable_path=None,
            capabilities=_BUBBLEWRAP_CAPABILITIES,
            message="Bubblewrap is supported only on Linux.",
        )

    executable_path = shutil.which(selected_backend.executable)

    if executable_path is None:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind.BUBBLEWRAP,
            status=SandboxBackendStatus.NOT_DETECTED,
            executable_path=None,
            capabilities=_BUBBLEWRAP_CAPABILITIES,
            message=f"Bubblewrap executable not found: {selected_backend.executable}",
        )

    try:
        await selected_backend.check_available()
    except SandboxUnavailableError as exc:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind.BUBBLEWRAP,
            status=SandboxBackendStatus.UNAVAILABLE,
            executable_path=Path(executable_path),
            capabilities=_BUBBLEWRAP_CAPABILITIES,
            message=str(exc),
        )

    return SandboxBackendReadiness(
        kind=SandboxBackendKind.BUBBLEWRAP,
        status=SandboxBackendStatus.READY,
        executable_path=Path(executable_path),
        capabilities=_BUBBLEWRAP_CAPABILITIES,
    )


async def inspect_oci_backend(
    backend: OCIContainerBackend,
) -> SandboxBackendReadiness:
    """Check OCI executable, daemon connectivity, and configured image."""
    executable_path = shutil.which(backend.executable)

    if executable_path is None:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind(backend.runtime),
            status=SandboxBackendStatus.NOT_DETECTED,
            executable_path=None,
            capabilities=_OCI_CAPABILITIES,
            message=f"OCI executable not found: {backend.executable}",
        )

    try:
        await backend.check_available()
    except OCIUnavailableError as exc:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind(backend.runtime),
            status=SandboxBackendStatus.UNAVAILABLE,
            executable_path=Path(executable_path),
            capabilities=_OCI_CAPABILITIES,
            message=str(exc),
        )

    try:
        image_available = await backend.check_image_available()
    except OCIUnavailableError as exc:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind(backend.runtime),
            status=SandboxBackendStatus.UNAVAILABLE,
            executable_path=Path(executable_path),
            capabilities=_OCI_CAPABILITIES,
            message=str(exc),
        )

    if not image_available:
        return SandboxBackendReadiness(
            kind=SandboxBackendKind(backend.runtime),
            status=SandboxBackendStatus.NOT_CONFIGURED,
            executable_path=Path(executable_path),
            capabilities=_OCI_CAPABILITIES,
            message=(
                f"Required container image is not available locally: {backend.image}"
            ),
        )

    capabilities = SandboxCapabilities(
        filesystem_isolation=True,
        network_isolation=True,
        execution_timeout=True,
        bounded_output=True,
        memory_limit=True,
        cpu_quota=True,
        non_root_execution=(backend.container_user.split(":", maxsplit=1)[0] != "0"),
    )

    return SandboxBackendReadiness(
        kind=SandboxBackendKind(backend.runtime),
        status=SandboxBackendStatus.READY,
        executable_path=Path(executable_path),
        capabilities=capabilities,
    )
