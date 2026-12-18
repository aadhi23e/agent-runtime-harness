"""Cross-backend sandbox security boundary regression tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_runtime.security.backend import BubblewrapSandboxBackend
from agent_runtime.security.oci_backend import OCIContainerBackend
from agent_runtime.security.sandbox import SandboxLimits, SandboxRequest


def make_request(
    workspace: Path,
    *,
    network_access: bool = False,
    environment: dict[str, str] | None = None,
) -> SandboxRequest:
    return SandboxRequest(
        request_id="boundary-test",
        command=("python3", "-c", "print('sandbox')"),
        working_directory=workspace,
        environment=environment or {},
        limits=SandboxLimits(network_access=network_access),
    )


def make_bubblewrap_command(
    request: SandboxRequest,
    workspace: Path,
) -> list[str]:
    return BubblewrapSandboxBackend._build_command(
        "bwrap",
        request,
        workspace,
    )


def make_oci_command(
    request: SandboxRequest,
    workspace: Path,
) -> list[str]:
    return OCIContainerBackend("python:3.14-slim")._build_command(
        "/usr/bin/docker",
        request,
        workspace,
        "boundary-test",
    )


@pytest.mark.parametrize(
    ("network_access", "expected_share_net"),
    [
        (False, False),
        (True, True),
    ],
)
def test_bubblewrap_network_namespace_defaults(
    tmp_path: Path,
    network_access: bool,
    expected_share_net: bool,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = make_bubblewrap_command(
        make_request(workspace, network_access=network_access),
        workspace.resolve(),
    )

    assert "--unshare-all" in command
    assert ("--share-net" in command) is expected_share_net


def test_bubblewrap_network_access_requires_explicit_opt_in(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = make_bubblewrap_command(
        make_request(workspace),
        workspace.resolve(),
    )

    assert "--unshare-all" in command
    assert "--share-net" not in command


@pytest.mark.parametrize(
    ("network_access", "expected"),
    [
        (False, "--network=none"),
        (True, "--network=bridge"),
    ],
)
def test_oci_network_configuration(
    tmp_path: Path,
    network_access: bool,
    expected: str,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = make_oci_command(
        make_request(workspace, network_access=network_access),
        workspace.resolve(),
    )

    assert expected in command

    other_mode = (
        "--network=bridge" if expected == "--network=none" else "--network=none"
    )
    assert other_mode not in command


def test_bubblewrap_environment_is_cleared_before_custom_values(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(
        workspace,
        environment={
            "APP_MODE": "production",
            "LOG_LEVEL": "INFO",
        },
    )

    command = make_bubblewrap_command(request, workspace.resolve())

    clear_index = command.index("--clearenv")
    app_mode_index = command.index("APP_MODE")

    assert clear_index < app_mode_index
    assert command[command.index("APP_MODE") - 1] == "--setenv"
    assert command[command.index("APP_MODE") + 1] == "production"
    assert command[command.index("LOG_LEVEL") + 1] == "INFO"


def test_bubblewrap_uses_controlled_base_environment(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    command = make_bubblewrap_command(
        make_request(workspace),
        workspace.resolve(),
    )

    assert "--clearenv" in command

    for variable in ("PATH", "HOME", "TMPDIR", "LANG"):
        assert variable in command


def test_oci_only_passes_requested_environment_arguments(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(
        workspace,
        environment={
            "APP_MODE": "production",
            "LOG_LEVEL": "INFO",
        },
    )

    command = make_oci_command(request, workspace.resolve())

    environment_arguments = [
        command[index + 1]
        for index, argument in enumerate(command[:-1])
        if argument == "--env"
    ]

    assert environment_arguments == [
        "APP_MODE=production",
        "LOG_LEVEL=INFO",
    ]


@pytest.mark.parametrize(
    "reserved_name",
    [
        "PATH",
        "HOME",
        "PYTHONPATH",
        "LD_PRELOAD",
        "NODE_OPTIONS",
    ],
)
def test_reserved_environment_variables_are_rejected(
    tmp_path: Path,
    reserved_name: str,
) -> None:
    with pytest.raises(ValueError):
        make_request(
            tmp_path,
            environment={reserved_name: "untrusted"},
        )


def test_both_backends_receive_the_same_request_environment(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(
        workspace,
        environment={
            "APP_MODE": "test",
            "FEATURE_ENABLED": "true",
        },
    )

    bubblewrap_command = make_bubblewrap_command(
        request,
        workspace.resolve(),
    )
    oci_command = make_oci_command(
        request,
        workspace.resolve(),
    )

    assert "APP_MODE" in bubblewrap_command
    assert "test" in bubblewrap_command
    assert "FEATURE_ENABLED" in bubblewrap_command
    assert "true" in bubblewrap_command

    assert "APP_MODE=test" in oci_command
    assert "FEATURE_ENABLED=true" in oci_command


def test_both_backends_default_to_network_isolation(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(workspace)

    bubblewrap_command = make_bubblewrap_command(
        request,
        workspace.resolve(),
    )
    oci_command = make_oci_command(
        request,
        workspace.resolve(),
    )

    assert "--unshare-all" in bubblewrap_command
    assert "--share-net" not in bubblewrap_command
    assert "--network=none" in oci_command


def test_both_backends_use_requested_workspace(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    request = make_request(workspace)

    bubblewrap_command = make_bubblewrap_command(
        request,
        workspace.resolve(),
    )
    oci_command = make_oci_command(
        request,
        workspace.resolve(),
    )

    assert str(workspace.resolve()) in bubblewrap_command

    mount_index = oci_command.index("--mount")
    mount_value = oci_command[mount_index + 1]

    assert f"source={workspace.resolve()}" in mount_value
    assert "target=/workspace" in mount_value
