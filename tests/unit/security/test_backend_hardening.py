"""Regression tests for Bubblewrap sandbox hardening."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxExecutionError,
)
from agent_runtime.security.sandbox import SandboxLimits, SandboxRequest


def make_request(workspace: Path) -> SandboxRequest:
    return SandboxRequest(
        request_id="hardening-test",
        command=("python3", "-c", "print('sandbox')"),
        working_directory=workspace,
        environment={
            "APP_MODE": "test",
            "LOG_LEVEL": "DEBUG",
        },
    )


def test_workspace_is_resolved(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    alias = tmp_path / "workspace-alias"
    alias.symlink_to(workspace, target_is_directory=True)

    resolved = BubblewrapSandboxBackend._validate_workspace(alias)

    assert resolved == workspace.resolve()


def test_workspace_must_exist(tmp_path: Path) -> None:
    missing = tmp_path / "missing"

    with pytest.raises(SandboxExecutionError, match="does not exist"):
        BubblewrapSandboxBackend._validate_workspace(missing)


def test_workspace_must_be_a_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("not a directory")

    with pytest.raises(SandboxExecutionError, match="existing directory"):
        BubblewrapSandboxBackend._validate_workspace(file_path)


def test_filesystem_root_is_rejected() -> None:
    with pytest.raises(SandboxExecutionError, match="filesystem root"):
        BubblewrapSandboxBackend._validate_workspace(Path("/"))


def test_workspace_must_be_a_path_object() -> None:
    with pytest.raises(SandboxExecutionError, match="pathlib.Path"):
        BubblewrapSandboxBackend._validate_workspace("workspace")  # type: ignore[arg-type]


def test_host_environment_is_minimal() -> None:
    environment = BubblewrapSandboxBackend._HOST_ENVIRONMENT

    assert environment == {
        "PATH": BubblewrapSandboxBackend._SYSTEM_PATH,
        "LANG": "C.UTF-8",
    }

    assert "LD_PRELOAD" not in environment
    assert "PYTHONPATH" not in environment
    assert "HOME" not in environment


def test_sandbox_command_uses_resolved_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    alias = tmp_path / "workspace-alias"
    alias.symlink_to(workspace, target_is_directory=True)

    request = make_request(alias)
    resolved = BubblewrapSandboxBackend._validate_workspace(request.working_directory)

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        resolved,
    )

    assert ["--bind", str(workspace.resolve()), "/workspace"] == (
        command[command.index("--bind") : command.index("--bind") + 3]
    )


def test_sandbox_command_clears_and_rebuilds_environment(
    tmp_path: Path,
) -> None:
    request = make_request(tmp_path)

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    assert "--clearenv" in command

    assert command[command.index("--setenv") : command.index("--setenv") + 3] == [
        "--setenv",
        "PATH",
        BubblewrapSandboxBackend._SYSTEM_PATH,
    ]

    assert ["--setenv", "HOME", "/tmp"] == (
        command[command.index("HOME") - 1 : command.index("HOME") + 2]
    )

    assert ["--setenv", "APP_MODE", "test"] == (
        command[command.index("APP_MODE") - 1 : command.index("APP_MODE") + 2]
    )

    assert ["--setenv", "LOG_LEVEL", "DEBUG"] == (
        command[command.index("LOG_LEVEL") - 1 : command.index("LOG_LEVEL") + 2]
    )


def test_network_is_disabled_by_default(tmp_path: Path) -> None:
    request = make_request(tmp_path)

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    assert "--unshare-all" in command
    assert "--share-net" not in command


def test_network_can_be_explicitly_enabled(tmp_path: Path) -> None:
    request = SandboxRequest(
        request_id="network-test",
        command=("python3", "-c", "print('network')"),
        working_directory=tmp_path,
        limits=SandboxLimits(network_access=True),
    )

    command = BubblewrapSandboxBackend._build_command(
        "/usr/bin/bwrap",
        request,
        tmp_path,
    )

    assert "--share-net" in command
