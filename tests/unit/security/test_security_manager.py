"""Tests for sandbox manager backend selection."""

from pathlib import Path

import pytest

import agent_runtime.security.manager as manager_module
from agent_runtime.security.discovery import SandboxBackendKind
from agent_runtime.security.manager import (
    SandboxBackendNotConfiguredError,
    SandboxBackendSelectionError,
    SandboxManager,
)
from agent_runtime.security.readiness import (
    SandboxBackendReadiness,
    SandboxBackendStatus,
    SandboxCapabilities,
)
from agent_runtime.security.sandbox import SandboxRequest, SandboxResult


def make_readiness(
    kind: SandboxBackendKind,
    status: SandboxBackendStatus = SandboxBackendStatus.READY,
) -> SandboxBackendReadiness:
    return SandboxBackendReadiness(
        kind=kind,
        status=status,
        executable_path=None,
        capabilities=SandboxCapabilities(),
        message=None if status is SandboxBackendStatus.READY else "Backend unavailable",
    )


class FakeBackend:
    def __init__(self, runtime: str | None = None) -> None:
        self.runtime = runtime
        self.executed_requests: list[SandboxRequest] = []

    async def execute(self, request: SandboxRequest) -> SandboxResult:
        self.executed_requests.append(request)
        return SandboxResult(
            request_id=request.request_id,
            exit_code=0,
            stdout=b"success",
            stderr=b"",
            duration_seconds=0.01,
        )


@pytest.fixture
def readiness_checks(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    statuses = {
        SandboxBackendKind.BUBBLEWRAP: SandboxBackendStatus.READY,
        SandboxBackendKind.DOCKER: SandboxBackendStatus.READY,
        SandboxBackendKind.PODMAN: SandboxBackendStatus.READY,
    }

    async def inspect_bubblewrap(backend: object) -> SandboxBackendReadiness:
        return make_readiness(
            SandboxBackendKind.BUBBLEWRAP,
            statuses[SandboxBackendKind.BUBBLEWRAP],
        )

    async def inspect_oci(backend: FakeBackend) -> SandboxBackendReadiness:
        kind = SandboxBackendKind(backend.runtime)
        return make_readiness(kind, statuses[kind])

    monkeypatch.setattr(
        manager_module,
        "inspect_bubblewrap_backend",
        inspect_bubblewrap,
    )
    monkeypatch.setattr(
        manager_module,
        "inspect_oci_backend",
        inspect_oci,
    )

    return statuses


def make_request(tmp_path: Path) -> SandboxRequest:
    return SandboxRequest(
        request_id="manager-test",
        command=("echo", "hello"),
        working_directory=tmp_path,
    )


@pytest.mark.asyncio
async def test_automatic_selection_uses_preference_order(
    readiness_checks: dict[str, object],
) -> None:
    bubblewrap = FakeBackend()
    docker = FakeBackend(runtime="docker")

    manager = SandboxManager(
        bubblewrap_backend=bubblewrap,
        oci_backend=docker,
        preferred_backends=(
            SandboxBackendKind.DOCKER,
            SandboxBackendKind.BUBBLEWRAP,
        ),
    )

    kind, backend = await manager.select_backend()

    assert kind is SandboxBackendKind.DOCKER
    assert backend is docker


@pytest.mark.asyncio
async def test_automatic_selection_skips_unavailable_backend(
    readiness_checks: dict[str, object],
) -> None:
    readiness_checks[SandboxBackendKind.BUBBLEWRAP] = SandboxBackendStatus.UNAVAILABLE

    bubblewrap = FakeBackend()
    docker = FakeBackend(runtime="docker")

    manager = SandboxManager(
        bubblewrap_backend=bubblewrap,
        oci_backend=docker,
    )

    kind, backend = await manager.select_backend()

    assert kind is SandboxBackendKind.DOCKER
    assert backend is docker


@pytest.mark.asyncio
async def test_explicit_selection_uses_requested_backend(
    readiness_checks: dict[str, object],
) -> None:
    bubblewrap = FakeBackend()
    docker = FakeBackend(runtime="docker")

    manager = SandboxManager(
        bubblewrap_backend=bubblewrap,
        oci_backend=docker,
    )

    kind, backend = await manager.select_backend(
        preferred_backend=SandboxBackendKind.DOCKER,
    )

    assert kind is SandboxBackendKind.DOCKER
    assert backend is docker


@pytest.mark.asyncio
async def test_explicit_selection_does_not_fallback(
    readiness_checks: dict[str, object],
) -> None:
    readiness_checks[SandboxBackendKind.BUBBLEWRAP] = SandboxBackendStatus.UNAVAILABLE

    manager = SandboxManager(
        bubblewrap_backend=FakeBackend(),
        oci_backend=FakeBackend(runtime="docker"),
    )

    with pytest.raises(SandboxBackendSelectionError, match="not ready"):
        await manager.select_backend(
            preferred_backend=SandboxBackendKind.BUBBLEWRAP,
        )


@pytest.mark.asyncio
async def test_unconfigured_backend_raises(
    readiness_checks: dict[str, object],
) -> None:
    manager = SandboxManager(
        oci_backend=FakeBackend(runtime="docker"),
    )

    with pytest.raises(SandboxBackendNotConfiguredError):
        await manager.select_backend(
            preferred_backend=SandboxBackendKind.BUBBLEWRAP,
        )


@pytest.mark.asyncio
async def test_no_ready_backend_raises(
    readiness_checks: dict[str, object],
) -> None:
    readiness_checks[SandboxBackendKind.BUBBLEWRAP] = SandboxBackendStatus.UNAVAILABLE

    manager = SandboxManager(
        bubblewrap_backend=FakeBackend(),
    )

    with pytest.raises(SandboxBackendSelectionError, match="No configured"):
        await manager.select_backend()


@pytest.mark.asyncio
async def test_execute_delegates_to_selected_backend(
    readiness_checks: dict[str, object],
    tmp_path: Path,
) -> None:
    docker = FakeBackend(runtime="docker")
    manager = SandboxManager(oci_backend=docker)
    request = make_request(tmp_path)

    result = await manager.execute(request)

    assert result.exit_code == 0
    assert result.stdout == b"success"
    assert docker.executed_requests == [request]


def test_duplicate_preferences_are_rejected() -> None:
    with pytest.raises(ValueError, match="duplicates"):
        SandboxManager(
            preferred_backends=(
                SandboxBackendKind.DOCKER,
                SandboxBackendKind.DOCKER,
            )
        )


def test_registered_backends_are_exposed() -> None:
    docker = FakeBackend(runtime="docker")
    manager = SandboxManager(oci_backend=docker)

    assert manager.registered_backends == (SandboxBackendKind.DOCKER,)
