"""Regression tests for OCI container hardening."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_runtime.security.oci_backend import (
    OCIContainerBackend,
    OCIExecutionError,
)
from agent_runtime.security.sandbox import SandboxLimits, SandboxRequest


def make_backend() -> OCIContainerBackend:
    return OCIContainerBackend(
        image="python:3.14-slim",
        runtime="docker",
    )


def make_request(workspace: Path) -> SandboxRequest:
    return SandboxRequest(
        request_id="oci-hardening-test",
        command=("python", "-c", "print('sandbox')"),
        working_directory=workspace,
        environment={
            "APP_MODE": "test",
            "LOG_LEVEL": "DEBUG",
        },
    )


def test_container_configuration_rejects_invalid_image() -> None:
    with pytest.raises(ValueError, match="image"):
        OCIContainerBackend(image="--privileged")


@pytest.mark.parametrize("cpus", [0, -1, float("nan"), float("inf")])
def test_container_configuration_rejects_invalid_cpu_limits(
    cpus: float,
) -> None:
    with pytest.raises(ValueError, match="cpus"):
        OCIContainerBackend(image="python:3.14-slim", cpus=cpus)


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("nan"), float("inf")],
)
def test_container_configuration_rejects_invalid_runtime_timeouts(
    timeout: float,
) -> None:
    with pytest.raises(ValueError, match="runtime_timeout_seconds"):
        OCIContainerBackend(
            image="python:3.14-slim",
            runtime_timeout_seconds=timeout,
        )


def test_workspace_is_resolved(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    alias = tmp_path / "workspace-alias"
    alias.symlink_to(workspace, target_is_directory=True)

    resolved = make_backend()._validate_workspace(alias)

    assert resolved == workspace.resolve()


def test_workspace_must_exist(tmp_path: Path) -> None:
    with pytest.raises(OCIExecutionError, match="does not exist"):
        make_backend()._validate_workspace(tmp_path / "missing")


def test_workspace_must_be_a_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("not a directory")

    with pytest.raises(OCIExecutionError, match="non-root directory"):
        make_backend()._validate_workspace(file_path)


def test_workspace_root_is_rejected() -> None:
    with pytest.raises(OCIExecutionError, match="non-root directory"):
        make_backend()._validate_workspace(Path("/"))


def test_workspace_path_with_comma_is_rejected(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace,unsafe"
    workspace.mkdir()

    with pytest.raises(OCIExecutionError, match="cannot contain commas"):
        make_backend()._validate_workspace(workspace)


def test_container_command_enforces_security_options(
    tmp_path: Path,
) -> None:
    backend = make_backend()
    request = make_request(tmp_path)

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    expected_options = [
        "--rm",
        "--init",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit",
        "128",
        "--cpus",
        "1.0",
        "--memory",
        "536870912",
        "--memory-swap",
        "536870912",
        "--ulimit",
        "core=0",
    ]

    for option in expected_options:
        assert option in command


def test_container_command_uses_non_root_identity(
    tmp_path: Path,
) -> None:
    backend = make_backend()
    request = make_request(tmp_path)

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    user_index = command.index("--user")
    assert command[user_index + 1] == "10001:10001"


def test_container_command_mounts_only_requested_workspace(
    tmp_path: Path,
) -> None:
    backend = make_backend()
    request = make_request(tmp_path)

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    mount_index = command.index("--mount")
    mount_value = command[mount_index + 1]

    assert mount_value == (
        f"type=bind,source={tmp_path},target=/workspace,bind-propagation=rprivate"
    )
    assert command[command.index("--workdir") + 1] == "/workspace"


def test_container_command_passes_only_request_environment(
    tmp_path: Path,
) -> None:
    backend = make_backend()
    request = make_request(tmp_path)

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    assert ["--env", "APP_MODE=test"] == (
        command[command.index("--env") : command.index("--env") + 2]
    )
    assert ["--env", "LOG_LEVEL=DEBUG"] == (
        command[
            command.index("--env", command.index("--env") + 1) : command.index(
                "--env", command.index("--env") + 1
            )
            + 2
        ]
    )


def test_network_is_disabled_by_default(tmp_path: Path) -> None:
    backend = make_backend()
    request = make_request(tmp_path)

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    assert "--network=none" in command
    assert "--network=bridge" not in command


def test_network_can_be_explicitly_enabled(tmp_path: Path) -> None:
    backend = make_backend()
    request = SandboxRequest(
        request_id="oci-network-test",
        command=("python", "-c", "print('network')"),
        working_directory=tmp_path,
        limits=SandboxLimits(network_access=True),
    )

    command = backend._build_command(
        "/usr/bin/docker",
        request,
        tmp_path,
        "agent-runtime-test",
    )

    assert "--network=bridge" in command


@pytest.mark.asyncio
async def test_cpu_time_limit_is_explicitly_unsupported(
    tmp_path: Path,
) -> None:
    backend = make_backend()

    request = SandboxRequest(
        request_id="oci-cpu-time-test",
        command=("python", "-c", "print('test')"),
        working_directory=tmp_path,
        limits=SandboxLimits(cpu_time_seconds=5),
    )

    with pytest.raises(OCIExecutionError, match="cpu_time_seconds"):
        await backend.execute(request)
