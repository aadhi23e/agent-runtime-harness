"""Tests for the OCI container sandbox backend."""

import asyncio
from pathlib import Path

import pytest

from agent_runtime.security.oci_backend import (
    OCIBackendError,
    OCIContainerBackend,
    OCIUnavailableError,
)
from agent_runtime.security.sandbox import SandboxLimits, SandboxRequest


def make_request(workspace: Path, **overrides: object) -> SandboxRequest:
    values: dict[str, object] = {
        "request_id": "oci-1",
        "command": ("python", "-c", "print('hello')"),
        "working_directory": workspace,
    }
    values.update(overrides)
    return SandboxRequest(**values)  # type: ignore[arg-type]


def test_backend_rejects_invalid_runtime() -> None:
    with pytest.raises(ValueError, match="runtime"):
        OCIContainerBackend("python:3.14-slim", runtime="containerd")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"image": ""},
        {"image": "  "},
        {"image": "python:3.14-slim", "container_user": ""},
        {"image": "python:3.14-slim", "default_memory_limit_bytes": 0},
        {"image": "python:3.14-slim", "max_processes": 0},
        {"image": "python:3.14-slim", "cpus": 0},
        {"image": "python:3.14-slim", "runtime_timeout_seconds": 0},
    ],
)
def test_backend_rejects_invalid_configuration(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        OCIContainerBackend(**kwargs)  # type: ignore[arg-type]


def test_backend_rejects_missing_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "agent_runtime.security.oci_backend.shutil.which",
        lambda _: None,
    )

    backend = OCIContainerBackend("python:3.14-slim")

    with pytest.raises(OCIUnavailableError, match="not found"):
        backend._resolve_executable()


def test_command_uses_secure_container_defaults(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(tmp_path),
        tmp_path,
        "agent-runtime-test",
    )

    assert "--read-only" in command
    assert "--network=none" in command
    assert "--cap-drop=ALL" in command
    assert "--security-opt=no-new-privileges" in command
    assert "--pull=never" in command
    assert "--rm" in command
    assert "--interactive" in command
    assert "--user" in command
    assert "10001:10001" in command
    assert "--pids-limit" in command
    assert "--cpus" in command
    assert "--memory" in command


def test_command_can_enable_network_explicitly(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")
    request = make_request(
        tmp_path,
        limits=SandboxLimits(network_access=True),
    )

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    assert "--network=bridge" in command
    assert "--network=none" not in command


def test_command_uses_requested_memory_limit(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")
    request = make_request(
        tmp_path,
        limits=SandboxLimits(memory_limit_bytes=268_435_456),
    )

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    memory_index = command.index("--memory")
    assert command[memory_index + 1] == "268435456"


def test_command_uses_default_memory_limit(tmp_path: Path) -> None:
    backend = OCIContainerBackend(
        "python:3.14-slim",
        default_memory_limit_bytes=134_217_728,
    )

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(tmp_path),
        tmp_path,
        "agent-runtime-test",
    )

    memory_index = command.index("--memory")
    assert command[memory_index + 1] == "134217728"


def test_command_includes_requested_environment(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")
    request = make_request(
        tmp_path,
        environment={"APP_MODE": "test"},
    )

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    env_index = command.index("--env")
    assert command[env_index + 1] == "APP_MODE=test"


def test_command_mounts_only_requested_workspace(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(tmp_path),
        tmp_path,
        "agent-runtime-test",
    )

    mount_index = command.index("--mount")
    mount = command[mount_index + 1]

    assert f"src={tmp_path}" in mount
    assert "dst=/workspace" in mount
    assert "--workdir" in command
    assert command[command.index("--workdir") + 1] == "/workspace"


def test_workspace_must_exist(tmp_path: Path) -> None:
    with pytest.raises(OCIBackendError, match="does not exist"):
        OCIContainerBackend._validate_workspace(tmp_path / "missing")


def test_workspace_must_be_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("test")

    with pytest.raises(OCIBackendError, match="directory"):
        OCIContainerBackend._validate_workspace(file_path)


@pytest.mark.asyncio
async def test_read_bounded_truncates_output() -> None:
    reader = asyncio.StreamReader()
    reader.feed_data(b"abcdefgh")
    reader.feed_eof()

    output, truncated = await OCIContainerBackend._read_bounded(reader, 5)

    assert output == b"abcde"
    assert truncated is True


@pytest.mark.asyncio
async def test_read_bounded_preserves_complete_output() -> None:
    reader = asyncio.StreamReader()
    reader.feed_data(b"hello")
    reader.feed_eof()

    output, truncated = await OCIContainerBackend._read_bounded(reader, 10)

    assert output == b"hello"
    assert truncated is False


@pytest.mark.asyncio
async def test_cpu_time_limit_is_rejected(tmp_path: Path) -> None:
    backend = OCIContainerBackend("python:3.14-slim")
    request = make_request(
        tmp_path,
        limits=SandboxLimits(cpu_time_seconds=5),
    )

    with pytest.raises(OCIBackendError, match="cpu_time_seconds"):
        await backend.execute(request)
