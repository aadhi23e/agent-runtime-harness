"""Tests for sandbox backend readiness reporting."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from agent_runtime.security import readiness
from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxUnavailableError,
)
from agent_runtime.security.discovery import SandboxBackendKind
from agent_runtime.security.oci_backend import (
    OCIContainerBackend,
    OCIUnavailableError,
)
from agent_runtime.security.readiness import (
    SandboxBackendStatus,
    inspect_bubblewrap_backend,
    inspect_oci_backend,
)


@pytest.mark.asyncio
async def test_bubblewrap_not_implemented_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.sys, "platform", "win32")

    result = await inspect_bubblewrap_backend()

    assert result.kind == SandboxBackendKind.BUBBLEWRAP
    assert result.status == SandboxBackendStatus.NOT_IMPLEMENTED
    assert not result.ready


@pytest.mark.asyncio
async def test_bubblewrap_not_detected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.sys, "platform", "linux")
    monkeypatch.setattr(readiness.shutil, "which", lambda _: None)

    result = await inspect_bubblewrap_backend()

    assert result.status == SandboxBackendStatus.NOT_DETECTED
    assert result.executable_path is None


@pytest.mark.asyncio
async def test_bubblewrap_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.sys, "platform", "linux")
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/bwrap",
    )

    backend = BubblewrapSandboxBackend()
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(return_value=True),
    )

    result = await inspect_bubblewrap_backend(backend)

    assert result.status == SandboxBackendStatus.READY
    assert result.ready
    assert result.executable_path == Path("/usr/bin/bwrap")
    assert result.capabilities.filesystem_isolation
    assert result.capabilities.network_isolation
    assert result.capabilities.execution_timeout
    assert result.capabilities.bounded_output
    assert not result.capabilities.memory_limit
    assert not result.capabilities.cpu_quota
    assert not result.capabilities.cpu_time_limit


@pytest.mark.asyncio
async def test_bubblewrap_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.sys, "platform", "linux")
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/bwrap",
    )

    backend = BubblewrapSandboxBackend()
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(side_effect=SandboxUnavailableError("Namespace creation denied.")),
    )

    result = await inspect_bubblewrap_backend(backend)

    assert result.status == SandboxBackendStatus.UNAVAILABLE
    assert "Namespace creation denied" in (result.message or "")


@pytest.mark.asyncio
async def test_oci_not_detected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(readiness.shutil, "which", lambda _: None)

    backend = OCIContainerBackend("python:3.14-slim")

    result = await inspect_oci_backend(backend)

    assert result.kind == SandboxBackendKind.DOCKER
    assert result.status == SandboxBackendStatus.NOT_DETECTED
    assert not result.ready


@pytest.mark.asyncio
async def test_oci_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/docker",
    )

    backend = OCIContainerBackend("python:3.14-slim")
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(side_effect=OCIUnavailableError("Docker daemon unavailable.")),
    )

    result = await inspect_oci_backend(backend)

    assert result.status == SandboxBackendStatus.UNAVAILABLE
    assert "daemon unavailable" in (result.message or "")


@pytest.mark.asyncio
async def test_oci_image_not_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/docker",
    )

    backend = OCIContainerBackend("python:3.14-slim")
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        backend,
        "check_image_available",
        AsyncMock(return_value=False),
    )

    result = await inspect_oci_backend(backend)

    assert result.status == SandboxBackendStatus.NOT_CONFIGURED
    assert "not available locally" in (result.message or "")


@pytest.mark.asyncio
async def test_oci_ready_reports_capabilities(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/docker",
    )

    backend = OCIContainerBackend("python:3.14-slim")
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        backend,
        "check_image_available",
        AsyncMock(return_value=True),
    )

    result = await inspect_oci_backend(backend)

    assert result.status == SandboxBackendStatus.READY
    assert result.ready
    assert result.capabilities.filesystem_isolation
    assert result.capabilities.network_isolation
    assert result.capabilities.memory_limit
    assert result.capabilities.cpu_quota
    assert result.capabilities.non_root_execution
    assert not result.capabilities.cpu_time_limit


@pytest.mark.asyncio
async def test_oci_root_user_is_not_reported_as_non_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        readiness.shutil,
        "which",
        lambda _: "/usr/bin/docker",
    )

    backend = OCIContainerBackend(
        "python:3.14-slim",
        container_user="0:0",
    )
    monkeypatch.setattr(
        backend,
        "check_available",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        backend,
        "check_image_available",
        AsyncMock(return_value=True),
    )

    result = await inspect_oci_backend(backend)

    assert result.ready
    assert not result.capabilities.non_root_execution
