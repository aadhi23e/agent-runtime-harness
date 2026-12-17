"""Linux Bubblewrap backend for isolated command execution."""

from __future__ import annotations

import asyncio
import os
import shutil
import signal
import sys
from pathlib import Path

from agent_runtime.security.sandbox import SandboxRequest, SandboxResult


class SandboxBackendError(RuntimeError):
    """Base error for sandbox backend failures."""


class SandboxUnavailableError(SandboxBackendError):
    """Raised when the sandbox backend cannot be used."""


class SandboxExecutionError(SandboxBackendError):
    """Raised when sandbox execution cannot be started."""


class BubblewrapSandboxBackend:
    """Execute commands inside a Bubblewrap filesystem and namespace sandbox.

    The host system runtime is mounted read-only. The requested workspace is
    mounted read-write at /workspace. Network access is disabled by default.

    Bubblewrap itself is launched with a minimal host environment. The
    sandbox receives a separate, explicitly constructed environment.
    """

    _SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

    _HOST_ENVIRONMENT = {
        "PATH": _SYSTEM_PATH,
        "LANG": "C.UTF-8",
    }

    _SYSTEM_DIRECTORIES = (
        "/usr",
        "/etc",
        "/bin",
        "/sbin",
        "/lib",
        "/lib64",
    )

    def __init__(
        self,
        executable: str = "bwrap",
        *,
        readiness_timeout_seconds: float = 5.0,
    ) -> None:
        if not isinstance(executable, str) or not executable.strip():
            raise ValueError("executable must be a non-empty string.")

        if (
            not isinstance(readiness_timeout_seconds, (int, float))
            or isinstance(readiness_timeout_seconds, bool)
            or readiness_timeout_seconds <= 0
        ):
            raise ValueError("readiness_timeout_seconds must be positive.")

        self._executable = executable
        self._readiness_timeout_seconds = float(readiness_timeout_seconds)

    @property
    def executable(self) -> str:
        """Configured Bubblewrap executable."""
        return self._executable

    async def check_available(self) -> bool:
        """Check whether Bubblewrap can create its required namespaces."""
        executable = self._resolve_executable()

        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                "--die-with-parent",
                "--unshare-all",
                "--ro-bind",
                "/",
                "/",
                "--",
                "/bin/true",
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                env=self._HOST_ENVIRONMENT,
            )
        except OSError as exc:
            raise SandboxUnavailableError(
                "Unable to start the Bubblewrap readiness check."
            ) from exc

        try:
            _, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self._readiness_timeout_seconds,
            )
        except TimeoutError as exc:
            process.kill()
            await process.wait()
            raise SandboxUnavailableError(
                "Bubblewrap namespace readiness check timed out."
            ) from exc

        if process.returncode != 0:
            detail = stderr.decode("utf-8", errors="replace").strip()
            raise SandboxUnavailableError(
                "Bubblewrap cannot create the required sandbox: "
                f"{detail or 'namespace check failed'}"
            )

        return True

    def _resolve_executable(self) -> str:
        if sys.platform != "linux":
            raise SandboxUnavailableError(
                "BubblewrapSandboxBackend is supported only on Linux."
            )

        executable = shutil.which(self._executable)
        if executable is None:
            raise SandboxUnavailableError(
                f"Bubblewrap executable not found: {self._executable}"
            )

        return executable

    @staticmethod
    def _validate_workspace(workspace: Path) -> Path:
        """Resolve and validate the workspace before mounting it."""
        if not isinstance(workspace, Path):
            raise SandboxExecutionError("The sandbox workspace must be a pathlib.Path.")

        try:
            resolved = workspace.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise SandboxExecutionError(
                "The sandbox workspace does not exist or cannot be resolved."
            ) from exc

        if not resolved.is_dir():
            raise SandboxExecutionError(
                "The sandbox workspace must be an existing directory."
            )

        if resolved == Path("/"):
            raise SandboxExecutionError(
                "The filesystem root cannot be used as a sandbox workspace."
            )

        return resolved

    @classmethod
    def _build_command(
        cls,
        executable: str,
        request: SandboxRequest,
        workspace: Path,
    ) -> list[str]:
        """Build the Bubblewrap command with controlled namespace settings."""
        command = [
            executable,
            "--die-with-parent",
            "--new-session",
            "--unshare-all",
        ]

        if request.limits.network_access:
            command.append("--share-net")

        # Expose the system runtime as read-only. The workspace is the only
        # explicitly writable host directory.
        for system_path in cls._SYSTEM_DIRECTORIES:
            if Path(system_path).exists():
                command.extend(["--ro-bind", system_path, system_path])

        command.extend(
            [
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--tmpfs",
                "/tmp",
                "--bind",
                str(workspace),
                "/workspace",
                "--chdir",
                "/workspace",
                "--clearenv",
                "--setenv",
                "PATH",
                cls._SYSTEM_PATH,
                "--setenv",
                "HOME",
                "/tmp",
                "--setenv",
                "TMPDIR",
                "/tmp",
                "--setenv",
                "LANG",
                "C.UTF-8",
            ]
        )

        # SandboxRequest validates reserved variables before this point.
        # Caller values therefore cannot override PATH, HOME, or loader settings.
        for key, value in sorted(request.environment.items()):
            command.extend(["--setenv", key, value])

        command.extend(["--", *request.command])
        return command

    @staticmethod
    async def _read_bounded(
        stream: asyncio.StreamReader,
        max_bytes: int,
    ) -> tuple[bytes, bool]:
        """Drain a stream while retaining at most max_bytes."""
        output = bytearray()
        truncated = False

        while chunk := await stream.read(64 * 1024):
            remaining = max_bytes - len(output)

            if remaining > 0:
                output.extend(chunk[:remaining])

            if len(chunk) > remaining:
                truncated = True

        return bytes(output), truncated

    @staticmethod
    async def _write_stdin(
        process: asyncio.subprocess.Process,
        data: bytes | None,
    ) -> None:
        """Write optional input and close the process stdin stream."""
        if process.stdin is None:
            return

        try:
            if data:
                process.stdin.write(data)
                await process.stdin.drain()
        except BrokenPipeError, ConnectionResetError:
            pass
        finally:
            process.stdin.close()
            try:
                await process.stdin.wait_closed()
            except BrokenPipeError, ConnectionResetError:
                pass

    @staticmethod
    def _kill_process_group(process: asyncio.subprocess.Process) -> None:
        """Kill the Bubblewrap process group if it is still running."""
        if process.returncode is not None:
            return

        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    async def execute(self, request: SandboxRequest) -> SandboxResult:
        """Execute a command inside the configured Bubblewrap sandbox."""
        if not isinstance(request, SandboxRequest):
            raise TypeError("request must be a SandboxRequest instance.")

        executable = self._resolve_executable()
        workspace = self._validate_workspace(request.working_directory)
        command = self._build_command(executable, request, workspace)

        loop = asyncio.get_running_loop()
        started_at = loop.time()

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
                env=self._HOST_ENVIRONMENT,
            )
        except OSError as exc:
            raise SandboxExecutionError(
                "Failed to start the Bubblewrap sandbox process."
            ) from exc

        assert process.stdout is not None
        assert process.stderr is not None

        stdout_task = asyncio.create_task(
            self._read_bounded(
                process.stdout,
                request.limits.max_output_bytes,
            )
        )
        stderr_task = asyncio.create_task(
            self._read_bounded(
                process.stderr,
                request.limits.max_output_bytes,
            )
        )
        stdin_task = asyncio.create_task(self._write_stdin(process, request.stdin))

        timed_out = False

        try:
            await asyncio.wait_for(
                process.wait(),
                timeout=request.limits.timeout_seconds,
            )
        except TimeoutError:
            timed_out = True
            self._kill_process_group(process)
            await process.wait()
        except BaseException:
            self._kill_process_group(process)
            await process.wait()
            raise
        finally:
            await stdin_task

        stdout, stdout_truncated = await stdout_task
        stderr, stderr_truncated = await stderr_task

        return SandboxResult(
            request_id=request.request_id,
            exit_code=process.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_seconds=loop.time() - started_at,
            timed_out=timed_out,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
        )
