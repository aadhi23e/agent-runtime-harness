"""Tests for sandbox contracts and backend protocol."""

from pathlib import Path

import pytest

from agent_runtime.security.sandbox import (
    SandboxBackend,
    SandboxLimits,
    SandboxRequest,
    SandboxResult,
)


def make_request(**overrides: object) -> SandboxRequest:
    values: dict[str, object] = {
        "request_id": "sandbox-1",
        "command": ("python", "-c", "print('hello')"),
        "working_directory": Path("/tmp/workspace"),
    }
    values.update(overrides)
    return SandboxRequest(**values)  # type: ignore[arg-type]


def test_sandbox_limits_defaults() -> None:
    limits = SandboxLimits()

    assert limits.timeout_seconds == 30.0
    assert limits.max_output_bytes == 1_048_576
    assert limits.memory_limit_bytes is None
    assert limits.cpu_time_seconds is None
    assert limits.network_access is False


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("timeout_seconds", 0),
        ("timeout_seconds", -1),
        ("timeout_seconds", float("inf")),
        ("timeout_seconds", float("nan")),
        ("max_output_bytes", 0),
        ("max_output_bytes", -1),
        ("memory_limit_bytes", 0),
        ("cpu_time_seconds", -1),
        ("network_access", "false"),
    ],
)
def test_sandbox_limits_reject_invalid_values(
    field: str,
    value: object,
) -> None:
    with pytest.raises(ValueError):
        SandboxLimits(**{field: value})


def test_sandbox_limits_accept_optional_resource_limits() -> None:
    limits = SandboxLimits(
        timeout_seconds=10,
        max_output_bytes=4096,
        memory_limit_bytes=256 * 1024 * 1024,
        cpu_time_seconds=5,
        network_access=False,
    )

    assert limits.memory_limit_bytes == 256 * 1024 * 1024
    assert limits.cpu_time_seconds == 5


def test_sandbox_request_normalizes_command_to_tuple() -> None:
    request = make_request(command=["python", "-V"])

    assert request.command == ("python", "-V")
    assert isinstance(request.command, tuple)


def test_sandbox_request_copies_and_freezes_environment() -> None:
    environment = {"MODE": "test"}
    request = make_request(environment=environment)

    environment["MODE"] = "changed"

    assert request.environment["MODE"] == "test"

    with pytest.raises(TypeError):
        request.environment["MODE"] = "changed"  # type: ignore[index]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("request_id", ""),
        ("request_id", "  "),
        ("command", ()),
        ("command", "python"),
        ("command", ("", "-V")),
        ("command", ("python", "\x00")),
        ("working_directory", "/tmp/workspace"),
        ("environment", {"INVALID=KEY": "value"}),
        ("environment", {"KEY": "bad\x00value"}),
        ("stdin", "not-bytes"),
        ("limits", object()),
    ],
)
def test_sandbox_request_rejects_invalid_values(
    field: str,
    value: object,
) -> None:
    with pytest.raises(ValueError):
        make_request(**{field: value})


def test_sandbox_result_accepts_successful_execution() -> None:
    result = SandboxResult(
        request_id="sandbox-1",
        exit_code=0,
        stdout=b"hello\n",
        stderr=b"",
        duration_seconds=0.25,
    )

    assert result.exit_code == 0
    assert result.stdout == b"hello\n"
    assert result.timed_out is False


def test_sandbox_result_supports_timeout_and_truncation() -> None:
    result = SandboxResult(
        request_id="sandbox-1",
        exit_code=None,
        stdout=b"partial",
        stderr=b"",
        duration_seconds=30.0,
        timed_out=True,
        stdout_truncated=True,
    )

    assert result.timed_out is True
    assert result.stdout_truncated is True


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("request_id", ""),
        ("exit_code", "zero"),
        ("stdout", "text"),
        ("stderr", "text"),
        ("duration_seconds", -1),
        ("duration_seconds", float("inf")),
        ("timed_out", "false"),
        ("stdout_truncated", 1),
        ("stderr_truncated", 1),
    ],
)
def test_sandbox_result_rejects_invalid_values(
    field: str,
    value: object,
) -> None:
    values: dict[str, object] = {
        "request_id": "sandbox-1",
        "exit_code": 0,
        "stdout": b"",
        "stderr": b"",
        "duration_seconds": 0.1,
    }
    values[field] = value

    with pytest.raises(ValueError):
        SandboxResult(**values)  # type: ignore[arg-type]


def test_sandbox_backend_protocol_is_runtime_checkable() -> None:
    class FakeSandboxBackend:
        async def execute(self, request: SandboxRequest) -> SandboxResult:
            return SandboxResult(
                request_id=request.request_id,
                exit_code=0,
                stdout=b"ok",
                stderr=b"",
                duration_seconds=0.01,
            )

    backend = FakeSandboxBackend()

    assert isinstance(backend, SandboxBackend)
