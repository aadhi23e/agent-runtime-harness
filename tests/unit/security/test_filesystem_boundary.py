"""Filesystem boundary regression tests for sandbox backends."""

from __future__ import annotations

from pathlib import Path

from agent_runtime.security.backend import BubblewrapSandboxBackend
from agent_runtime.security.oci_backend import OCIContainerBackend
from agent_runtime.security.sandbox import SandboxRequest


def make_request(workspace: Path) -> SandboxRequest:
    return SandboxRequest(
        request_id="filesystem-boundary-test",
        command=("python3", "-c", "print('filesystem test')"),
        working_directory=workspace,
    )


def test_bubblewrap_only_exposes_workspace_as_writable_host_mount(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(workspace)
    resolved_workspace = workspace.resolve()

    command = BubblewrapSandboxBackend._build_command(
        "bwrap",
        request,
        resolved_workspace,
    )

    bind_operations: list[tuple[str, str, str]] = []

    for index, argument in enumerate(command[:-2]):
        if argument in {"--bind", "--ro-bind"}:
            bind_operations.append(
                (
                    argument,
                    command[index + 1],
                    command[index + 2],
                )
            )

    writable_mounts = [
        (source, target)
        for operation, source, target in bind_operations
        if operation == "--bind"
    ]

    assert writable_mounts == [(str(resolved_workspace), "/workspace")]


def test_bubblewrap_system_mounts_are_read_only(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = BubblewrapSandboxBackend._build_command(
        "bwrap",
        make_request(workspace),
        workspace.resolve(),
    )

    read_only_mounts: list[tuple[str, str]] = []

    for index, argument in enumerate(command[:-2]):
        if argument == "--ro-bind":
            read_only_mounts.append((command[index + 1], command[index + 2]))

    assert read_only_mounts

    for source, target in read_only_mounts:
        assert source == target
        assert source in BubblewrapSandboxBackend._SYSTEM_DIRECTORIES


def test_bubblewrap_does_not_bind_host_root(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = BubblewrapSandboxBackend._build_command(
        "bwrap",
        make_request(workspace),
        workspace.resolve(),
    )

    for index, argument in enumerate(command[:-2]):
        if argument in {"--bind", "--ro-bind"}:
            source = command[index + 1]
            target = command[index + 2]

            assert not (source == "/" and target == "/")


def test_bubblewrap_uses_private_temporary_filesystem(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = BubblewrapSandboxBackend._build_command(
        "bwrap",
        make_request(workspace),
        workspace.resolve(),
    )

    tmpfs_index = command.index("--tmpfs")

    assert command[tmpfs_index + 1] == "/tmp"


def test_oci_only_mounts_requested_host_workspace(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    backend = OCIContainerBackend("python:3.14-slim")

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(workspace),
        workspace.resolve(),
        "filesystem-boundary-test",
    )

    mount_values = [
        command[index + 1]
        for index, argument in enumerate(command[:-1])
        if argument == "--mount"
    ]

    assert mount_values == [
        (
            f"type=bind,source={workspace.resolve()},"
            "target=/workspace,bind-propagation=rprivate"
        )
    ]

    assert "--volume" not in command
    assert "-v" not in command


def test_oci_container_root_filesystem_is_read_only(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    backend = OCIContainerBackend("python:3.14-slim")

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(workspace),
        workspace.resolve(),
        "filesystem-boundary-test",
    )

    assert "--read-only" in command


def test_oci_temporary_filesystem_is_separate_from_host_workspace(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    backend = OCIContainerBackend("python:3.14-slim")

    command = backend._build_command(
        "/usr/bin/docker",
        make_request(workspace),
        workspace.resolve(),
        "filesystem-boundary-test",
    )

    tmpfs_index = command.index("--tmpfs")
    tmpfs_value = command[tmpfs_index + 1]

    assert tmpfs_value.startswith("/tmp:rw,noexec,nosuid,nodev")
