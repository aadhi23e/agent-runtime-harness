"""Contracts for isolated command execution."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from types import MappingProxyType
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class SandboxLimits:
    """Resource and capability limits requested for sandbox execution."""

    timeout_seconds: float = 30.0
    max_output_bytes: int = 1_048_576
    memory_limit_bytes: int | None = None
    cpu_time_seconds: int | None = None
    network_access: bool = False

    def __post_init__(self) -> None:
        if (
            not isinstance(self.timeout_seconds, (int, float))
            or isinstance(self.timeout_seconds, bool)
            or not isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a finite positive number.")

        if (
            not isinstance(self.max_output_bytes, int)
            or isinstance(self.max_output_bytes, bool)
            or self.max_output_bytes <= 0
        ):
            raise ValueError("max_output_bytes must be a positive integer.")

        if self.memory_limit_bytes is not None and (
            not isinstance(self.memory_limit_bytes, int)
            or isinstance(self.memory_limit_bytes, bool)
            or self.memory_limit_bytes <= 0
        ):
            raise ValueError("memory_limit_bytes must be a positive integer.")

        if self.cpu_time_seconds is not None and (
            not isinstance(self.cpu_time_seconds, int)
            or isinstance(self.cpu_time_seconds, bool)
            or self.cpu_time_seconds <= 0
        ):
            raise ValueError("cpu_time_seconds must be a positive integer.")

        if not isinstance(self.network_access, bool):
            raise ValueError("network_access must be a boolean.")


@dataclass(frozen=True, slots=True)
class SandboxRequest:
    """A command and its execution requirements."""

    request_id: str
    command: Sequence[str]
    working_directory: Path
    environment: Mapping[str, str] = field(default_factory=dict)
    stdin: bytes | None = None
    limits: SandboxLimits = field(default_factory=SandboxLimits)

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str) or not self.request_id.strip():
            raise ValueError("request_id must be a non-empty string.")

        if isinstance(self.command, (str, bytes)):
            raise ValueError("command must be a sequence of arguments.")

        command = tuple(self.command)
        if not command or any(
            not isinstance(argument, str) or "\x00" in argument for argument in command
        ):
            raise ValueError("command must contain valid string arguments.")

        if not command[0].strip():
            raise ValueError("The executable name must not be empty.")

        if not isinstance(self.working_directory, Path):
            raise ValueError("working_directory must be a pathlib.Path.")

        environment = dict(self.environment)
        for key, value in environment.items():
            if (
                not isinstance(key, str)
                or not key
                or "=" in key
                or "\x00" in key
                or not isinstance(value, str)
                or "\x00" in value
            ):
                raise ValueError("environment must contain valid string entries.")

        if self.stdin is not None and not isinstance(self.stdin, bytes):
            raise ValueError("stdin must be bytes or None.")

        if not isinstance(self.limits, SandboxLimits):
            raise ValueError("limits must be a SandboxLimits instance.")

        object.__setattr__(self, "command", command)
        object.__setattr__(
            self,
            "environment",
            MappingProxyType(environment),
        )


@dataclass(frozen=True, slots=True)
class SandboxResult:
    """The outcome of a sandbox execution."""

    request_id: str
    exit_code: int | None
    stdout: bytes
    stderr: bytes
    duration_seconds: float
    timed_out: bool = False
    stdout_truncated: bool = False
    stderr_truncated: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str) or not self.request_id.strip():
            raise ValueError("request_id must be a non-empty string.")

        if self.exit_code is not None and (
            not isinstance(self.exit_code, int) or isinstance(self.exit_code, bool)
        ):
            raise ValueError("exit_code must be an integer or None.")

        if not isinstance(self.stdout, bytes):
            raise ValueError("stdout must be bytes.")

        if not isinstance(self.stderr, bytes):
            raise ValueError("stderr must be bytes.")

        if (
            not isinstance(self.duration_seconds, (int, float))
            or isinstance(self.duration_seconds, bool)
            or not isfinite(self.duration_seconds)
            or self.duration_seconds < 0
        ):
            raise ValueError("duration_seconds must be a finite non-negative number.")

        if not isinstance(self.timed_out, bool):
            raise ValueError("timed_out must be a boolean.")

        if not isinstance(self.stdout_truncated, bool):
            raise ValueError("stdout_truncated must be a boolean.")

        if not isinstance(self.stderr_truncated, bool):
            raise ValueError("stderr_truncated must be a boolean.")


@runtime_checkable
class SandboxBackend(Protocol):
    """Backend capable of executing commands in an isolated environment."""

    async def execute(self, request: SandboxRequest) -> SandboxResult:
        """Execute a command and return its captured result."""
        ...
