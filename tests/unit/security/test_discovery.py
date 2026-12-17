"""Tests for cross-platform sandbox discovery."""

from pathlib import Path

import pytest

from agent_runtime.security.discovery import (
    SandboxBackendKind,
    SandboxPlatform,
    discover_sandbox_backends,
)


def fake_which(
    available: dict[str, str],
):
    def which(executable: str) -> str | None:
        return available.get(executable)

    return which


def test_linux_discovers_bubblewrap_and_oci_runtimes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which(
            {
                "bwrap": "/usr/bin/bwrap",
                "docker": "/usr/bin/docker",
                "podman": "/usr/bin/podman",
            }
        ),
    )

    result = discover_sandbox_backends(platform="linux")

    assert result.platform == SandboxPlatform.LINUX
    assert len(result.candidates) == 3
    assert result.recommended_backend == SandboxBackendKind.BUBBLEWRAP


def test_linux_without_bubblewrap_has_no_selectable_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which({"docker": "/usr/bin/docker"}),
    )

    result = discover_sandbox_backends(platform="linux")

    assert result.recommended_backend is None
    assert result.has_selectable_backend is False


@pytest.mark.parametrize(
    "platform",
    ["win32", "darwin"],
)
def test_non_linux_platform_detects_oci_runtimes(
    platform: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which(
            {
                "docker": "C:/Program Files/Docker/docker.exe",
                "podman": "/usr/local/bin/podman",
            }
        ),
    )

    result = discover_sandbox_backends(platform=platform)

    expected_platform = (
        SandboxPlatform.WINDOWS if platform == "win32" else SandboxPlatform.MACOS
    )

    assert result.platform == expected_platform
    assert result.recommended_backend is None
    assert result.has_selectable_backend is False

    assert all(
        candidate.detected and not candidate.implemented
        for candidate in result.candidates
    )


def test_windows_without_container_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which({}),
    )

    result = discover_sandbox_backends(platform="win32")

    assert result.platform == SandboxPlatform.WINDOWS
    assert result.candidates
    assert not result.has_selectable_backend
    assert result.selectable_backends == ()


def test_unsupported_platform_returns_no_candidates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which(
            {
                "docker": "/usr/bin/docker",
                "podman": "/usr/bin/podman",
            }
        ),
    )

    result = discover_sandbox_backends(platform="freebsd")

    assert result.platform == SandboxPlatform.UNSUPPORTED
    assert result.candidates == ()
    assert result.recommended_backend is None


def test_detected_oci_runtime_is_not_marked_implemented(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which({"docker": "/usr/bin/docker"}),
    )

    result = discover_sandbox_backends(platform="win32")

    docker = next(
        candidate
        for candidate in result.candidates
        if candidate.kind == SandboxBackendKind.DOCKER
    )

    assert docker.detected is True
    assert docker.implemented is False
    assert docker.selectable is False
    assert docker.executable_path == Path("/usr/bin/docker")


def test_missing_executable_is_not_detected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.discovery.shutil.which",
        fake_which({}),
    )

    result = discover_sandbox_backends(platform="linux")

    bubblewrap = result.candidates[0]

    assert bubblewrap.kind == SandboxBackendKind.BUBBLEWRAP
    assert bubblewrap.detected is False
    assert bubblewrap.executable_path is None
    assert bubblewrap.selectable is False
