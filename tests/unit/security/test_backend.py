"""Tests for the Bubblewrap sandbox backend."""

import asyncio
from pathlib import Path

import pytest

from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxExecutionError,
    SandboxUnavailableError,
)
from agent_runtime.security.sandbox import SandboxLimits, SandboxRequest


def make_request(workspace: Path, **overrides: object) -> SandboxRequest:
    values: dict[str, object] = {
        "request_id": "sandbox-1",
        "command": ("python", "-c", "print('hello')"),
        "working_directory": workspace,
    }
    values.update(overrides)
    return SandboxRequest(**values)  # type: ignore[arg-type]


def test_backend_rejects_non_linux_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agent_runtime.security.backend.sys.platform", "win32")

    backend = BubblewrapSandboxBackend()

    with pytest.raises(SandboxUnavailableError, match="Linux"):
        backend._resolve_executable()


def test_backend_rejects_missing_bubblewrap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("agent_runtime.security.backend.sys.platform", "linux")
    monkeypatch.setattr(
        "agent_runtime.security.backend.shutil.which",
        lambda _: None,
    )

    backend = BubblewrapSandboxBackend()

    with pytest.raises(SandboxUnavailableError, match="not found"):
        backend._resolve_executable()


def test_backend_rejects_invalid_executable() -> None:
    with pytest.raises(ValueError):
        BubblewrapSandboxBackend("")


def test_workspace_must_exist(tmp_path: Path) -> None:
    missing = tmp_path / "missing"

    with pytest.raises(SandboxExecutionError, match="does not exist"):
        BubblewrapSandboxBackend._validate_workspace(missing)


def test_workspace_must_be_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("test")

    with pytest.raises(SandboxExecutionError, match="directory"):
        BubblewrapSandboxBackend._validate_workspace(file_path)


def test_command_disables_network_by_default(tmp_path: Path) -> None:
    request = make_request(tmp_path)

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    assert "--unshare-all" in command
    assert "--share-net" not in command
    assert "--chdir" in command
    assert "/workspace" in command
    assert "--clearenv" in command


def test_command_can_explicitly_enable_network(tmp_path: Path) -> None:
    request = make_request(
        tmp_path,
        limits=SandboxLimits(network_access=True),
    )

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    assert "--unshare-all" in command
    assert "--share-net" in command


def test_command_includes_environment_variables(tmp_path: Path) -> None:
    request = make_request(
        tmp_path,
        environment={"APP_MODE": "test"},
    )

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    index = command.index("APP_MODE")

    assert command[index + 1] == "test"


def test_command_uses_workspace_as_writable_mount(tmp_path: Path) -> None:
    request = make_request(tmp_path)

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    bind_index = command.index("--bind")

    assert command[bind_index + 1] == str(tmp_path)
    assert command[bind_index + 2] == "/workspace"


@pytest.mark.asyncio
async def test_read_bounded_keeps_only_configured_bytes() -> None:
    reader = asyncio.StreamReader()
    reader.feed_data(b"abcdefgh")
    reader.feed_eof()

    output, truncated = await BubblewrapSandboxBackend._read_bounded(
        reader,
        5,
    )

    assert output == b"abcde"
    assert truncated is True


@pytest.mark.asyncio
async def test_read_bounded_reports_no_truncation() -> None:
    reader = asyncio.StreamReader()
    reader.feed_data(b"hello")
    reader.feed_eof()

    output, truncated = await BubblewrapSandboxBackend._read_bounded(
        reader,
        10,
    )

    assert output == b"hello"
    assert truncated is False
