"""Central manager for sandbox backend selection and execution."""

from __future__ import annotations

from collections.abc import Sequence

from agent_runtime.security.backend import BubblewrapSandboxBackend
from agent_runtime.security.discovery import SandboxBackendKind
from agent_runtime.security.oci_backend import OCIContainerBackend
from agent_runtime.security.readiness import (
    SandboxBackendReadiness,
    # SandboxBackendStatus,
    inspect_bubblewrap_backend,
    inspect_oci_backend,
)
from agent_runtime.security.sandbox import SandboxRequest, SandboxResult


class SandboxManagerError(RuntimeError):
    """Base exception for sandbox manager failures."""


class SandboxBackendNotConfiguredError(SandboxManagerError):
    """Raised when a requested backend is not registered."""


class SandboxBackendSelectionError(SandboxManagerError):
    """Raised when no suitable sandbox backend can be selected."""


class SandboxManager:
    """Select and execute commands using configured sandbox backends.

    Automatic selection checks backends in the configured preference order.
    Explicit selection checks only the requested backend.

    The manager does not retry commands on another backend after execution
    starts, because the command may already have caused side effects.
    """

    def __init__(
        self,
        *,
        bubblewrap_backend: BubblewrapSandboxBackend | None = None,
        oci_backend: OCIContainerBackend | None = None,
        preferred_backends: Sequence[SandboxBackendKind] | None = None,
    ) -> None:
        backends: dict[
            SandboxBackendKind, BubblewrapSandboxBackend | OCIContainerBackend
        ] = {}

        if bubblewrap_backend is not None:
            backends[SandboxBackendKind.BUBBLEWRAP] = bubblewrap_backend

        if oci_backend is not None:
            try:
                oci_kind = SandboxBackendKind(oci_backend.runtime)
            except ValueError as exc:
                raise ValueError(
                    f"Unsupported OCI runtime: {oci_backend.runtime!r}"
                ) from exc

            if oci_kind not in (SandboxBackendKind.DOCKER, SandboxBackendKind.PODMAN):
                raise ValueError(f"Unsupported OCI runtime: {oci_backend.runtime!r}")

            if oci_kind in backends:
                raise ValueError(f"Backend already registered: {oci_kind.value}")

            backends[oci_kind] = oci_backend

        if preferred_backends is None:
            preferences = (
                SandboxBackendKind.BUBBLEWRAP,
                SandboxBackendKind.DOCKER,
                SandboxBackendKind.PODMAN,
            )
        else:
            preferences = tuple(SandboxBackendKind(item) for item in preferred_backends)

        if len(preferences) != len(set(preferences)):
            raise ValueError("preferred_backends cannot contain duplicates")

        self._backends = backends
        self._preferred_backends = preferences

    @property
    def registered_backends(self) -> tuple[SandboxBackendKind, ...]:
        """Return the registered backend kinds."""
        return tuple(self._backends)

    @property
    def preferred_backends(self) -> tuple[SandboxBackendKind, ...]:
        """Return the configured automatic-selection order."""
        return self._preferred_backends

    async def inspect_backends(self) -> tuple[SandboxBackendReadiness, ...]:
        """Inspect readiness for every registered backend."""
        readiness: list[SandboxBackendReadiness] = []

        for kind, backend in self._backends.items():
            if kind is SandboxBackendKind.BUBBLEWRAP:
                result = await inspect_bubblewrap_backend(backend)
            else:
                result = await inspect_oci_backend(backend)

            readiness.append(result)

        return tuple(readiness)

    async def select_backend(
        self,
        *,
        preferred_backend: SandboxBackendKind | None = None,
    ) -> tuple[
        SandboxBackendKind,
        BubblewrapSandboxBackend | OCIContainerBackend,
    ]:
        """Select a ready backend without executing a command.

        If ``preferred_backend`` is supplied, only that backend is considered.
        Otherwise, registered backends are considered in preference order.
        """
        if preferred_backend is not None:
            kind = SandboxBackendKind(preferred_backend)

            if kind not in self._backends:
                raise SandboxBackendNotConfiguredError(
                    f"Sandbox backend is not configured: {kind.value}"
                )

            readiness_results = await self.inspect_backends()
            readiness_by_kind = {item.kind: item for item in readiness_results}
            readiness = readiness_by_kind[kind]

            if not readiness.ready:
                detail = readiness.message or readiness.status.value
                raise SandboxBackendSelectionError(
                    f"Requested sandbox backend is not ready ({kind.value}): {detail}"
                )

            return kind, self._backends[kind]

        if not self._backends:
            raise SandboxBackendSelectionError(
                "No sandbox backends have been configured."
            )

        readiness_results = await self.inspect_backends()
        readiness_by_kind = {item.kind: item for item in readiness_results}

        for kind in self._preferred_backends:
            backend = self._backends.get(kind)
            readiness = readiness_by_kind.get(kind)

            if backend is not None and readiness is not None and readiness.ready:
                return kind, backend

        details = [
            f"{item.kind.value}: {item.status.value}"
            + (f" ({item.message})" if item.message else "")
            for item in readiness_results
        ]
        detail_text = "; ".join(details) or "No registered backends were inspected."

        raise SandboxBackendSelectionError(
            f"No configured sandbox backend is ready. {detail_text}"
        )

    async def execute(
        self,
        request: SandboxRequest,
        *,
        preferred_backend: SandboxBackendKind | None = None,
    ) -> SandboxResult:
        """Select a ready backend and execute the sandbox request.

        Execution errors are propagated. The manager does not retry the
        request on another backend.
        """
        _, backend = await self.select_backend(
            preferred_backend=preferred_backend,
        )
        return await backend.execute(request)
