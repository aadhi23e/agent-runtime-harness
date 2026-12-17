"""Cross-platform discovery of available sandbox backends."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class SandboxPlatform(StrEnum):
    """Operating systems supported by sandbox discovery."""

    LINUX = "linux"
    WINDOWS = "windows"
    MACOS = "macos"
    UNSUPPORTED = "unsupported"


class SandboxBackendKind(StrEnum):
    """Known sandbox backend implementations and runtimes."""

    BUBBLEWRAP = "bubblewrap"
    DOCKER = "docker"
    PODMAN = "podman"


@dataclass(frozen=True, slots=True)
class SandboxBackendCandidate:
    """Discovery information for one potential sandbox backend."""

    kind: SandboxBackendKind
    executable: str
    executable_path: Path | None
    detected: bool
    implemented: bool

    @property
    def selectable(self) -> bool:
        """Whether this SDK currently has an adapter and found its executable."""
        return self.detected and self.implemented


@dataclass(frozen=True, slots=True)
class SandboxDiscovery:
    """Sandbox discovery results for the current execution environment."""

    platform: SandboxPlatform
    candidates: tuple[SandboxBackendCandidate, ...]

    @property
    def selectable_backends(self) -> tuple[SandboxBackendCandidate, ...]:
        """Return backends that have an SDK adapter and detected executable."""
        return tuple(candidate for candidate in self.candidates if candidate.selectable)

    @property
    def recommended_backend(self) -> SandboxBackendKind | None:
        """Return the preferred currently selectable backend, if any."""
        for kind in (
            SandboxBackendKind.BUBBLEWRAP,
            SandboxBackendKind.DOCKER,
            SandboxBackendKind.PODMAN,
        ):
            if any(
                candidate.kind == kind and candidate.selectable
                for candidate in self.candidates
            ):
                return kind

        return None

    @property
    def has_selectable_backend(self) -> bool:
        """Whether at least one discovered backend is selectable."""
        return self.recommended_backend is not None


def _detect_platform(platform: str | None = None) -> SandboxPlatform:
    value = sys.platform if platform is None else platform

    if value.startswith("linux"):
        return SandboxPlatform.LINUX

    if value.startswith("win"):
        return SandboxPlatform.WINDOWS

    if value == "darwin":
        return SandboxPlatform.MACOS

    return SandboxPlatform.UNSUPPORTED


def _candidate(
    kind: SandboxBackendKind,
    executable: str,
    *,
    implemented: bool,
) -> SandboxBackendCandidate:
    executable_path = shutil.which(executable)

    return SandboxBackendCandidate(
        kind=kind,
        executable=executable,
        executable_path=Path(executable_path) if executable_path else None,
        detected=executable_path is not None,
        implemented=implemented,
    )


def discover_sandbox_backends(
    *,
    platform: str | None = None,
) -> SandboxDiscovery:
    """Discover known sandbox runtimes on the current platform.

    Discovery checks executable presence only. It does not claim that a
    container daemon is running, that namespace creation is permitted, or
    that the host is correctly configured for isolation.

    Bubblewrap is the only backend currently implemented by this SDK.
    Docker and Podman are detected as future cross-platform backend options.
    """
    detected_platform = _detect_platform(platform)

    if detected_platform == SandboxPlatform.UNSUPPORTED:
        return SandboxDiscovery(
            platform=detected_platform,
            candidates=(),
        )

    candidates: list[SandboxBackendCandidate] = []

    if detected_platform == SandboxPlatform.LINUX:
        candidates.append(
            _candidate(
                SandboxBackendKind.BUBBLEWRAP,
                "bwrap",
                implemented=True,
            )
        )

    # OCI runtimes are detected on Linux, Windows, and macOS.
    # Their SDK adapter is intentionally not marked implemented yet.
    candidates.extend(
        [
            _candidate(
                SandboxBackendKind.DOCKER,
                "docker",
                implemented=False,
            ),
            _candidate(
                SandboxBackendKind.PODMAN,
                "podman",
                implemented=False,
            ),
        ]
    )

    return SandboxDiscovery(
        platform=detected_platform,
        candidates=tuple(candidates),
    )
