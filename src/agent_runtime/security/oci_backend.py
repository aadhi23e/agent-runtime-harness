"""OCI container backend for isolated command execution."""

from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path

from agent_runtime.security.sandbox import SandboxRequest, SandboxResult


class OCIBackendError(RuntimeError):
    """Base error for OCI sandbox backend failures."""


class OCIUnavailableError(OCIBackendError):
    """Raised when the OCI runtime or its daemon is unavailable."""


class OCIExecutionError(OCIBackendError):
    """Raised when an OCI container cannot be started or managed."""


class OCIContainerBackend:
    """Execute commands inside hardened Linux containers using Docker or Podman.

    The backend requires a pre-existing image. It never pulls images
    automatically. The container root filesystem is read-only, networking
    is disabled, and only the requested workspace is writable.

    This backend provides container isolation, not a guarantee equivalent
    to a dedicated virtual machine or a separately hardened host.
    """

    def __init__(
        self,
        image: str,
        *,
        runtime: str = "docker",
        executable: str | None = None,
        container_user: str = "10001:10001",
        default_memory_limit_bytes: int = 536_870_912,
        max_processes: int = 128,
        cpus: float = 1.0,
        runtime_timeout_seconds: float = 10.0,
    ) -> None:
        if runtime not in {"docker", "podman"}:
            raise ValueError("runtime must be 'docker' or 'podman'.")

        if not isinstance(image, str) or not image.strip():
            raise ValueError("image must be a non-empty image reference.")

        if not isinstance(container_user, str) or not container_user.strip():
            raise ValueError("container_user must be a non-empty string.")

        if (
            not isinstance(default_memory_limit_bytes, int)
            or isinstance(default_memory_limit_bytes, bool)
            or default_memory_limit_bytes <= 0
        ):
            raise ValueError("default_memory_limit_bytes must be positive.")

        if (
            not isinstance(max_processes, int)
            or isinstance(max_processes, bool)
            or max_processes <= 0
        ):
            raise ValueError("max_processes must be a positive integer.")

        if not isinstance(cpus, (int, float)) or isinstance(cpus, bool) or cpus <= 0:
            raise ValueError("cpus must be positive.")

        if (
            not isinstance(runtime_timeout_seconds, (int, float))
            or isinstance(runtime_timeout_seconds, bool)
            or runtime_timeout_seconds <= 0
        ):
            raise ValueError("runtime_timeout_seconds must be positive.")

        self._runtime = runtime
        self._executable = executable or runtime
        self._image = image
        self._container_user = container_user
        self._default_memory_limit_bytes = default_memory_limit_bytes
        self._max_processes = max_processes
        self._cpus = float(cpus)
        self._runtime_timeout_seconds = float(runtime_timeout_seconds)

    def _resolve_executable(self) -> str:
        executable = shutil.which(self._executable)
        if executable is None:
            raise OCIUnavailableError(
                f"{self._runtime} executable not found: {self._executable}"
            )
        return executable

    async def check_available(self) -> bool:
        """Check whether the CLI can communicate with its container daemon."""
        executable = self._resolve_executable()

        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                "info",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise OCIUnavailableError(
                f"Unable to start the {self._runtime} runtime."
            ) from exc

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self._runtime_timeout_seconds,
            )
        except TimeoutError as exc:
            process.kill()
            await process.wait()
            raise OCIUnavailableError(
                f"{self._runtime} daemon check timed out."
            ) from exc

        if process.returncode != 0:
            detail = stderr.decode("utf-8", errors="replace").strip()
            raise OCIUnavailableError(
                f"{self._runtime} daemon is unavailable: {detail or 'info failed'}"
            )

        return bool(stdout or process.returncode == 0)

    @staticmethod
    def _validate_workspace(workspace: Path) -> Path:
        try:
            resolved = workspace.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise OCIExecutionError(
                "The sandbox workspace does not exist or cannot be resolved."
            ) from exc

        if not resolved.is_dir() or resolved == Path("/"):
            raise OCIExecutionError(
                "The sandbox workspace must be an existing non-root directory."
            )

        return resolved

    def _build_command(
        self,
        executable: str,
        request: SandboxRequest,
        workspace: Path,
        container_name: str,
    ) -> list[str]:
        memory_limit = (
            request.limits.memory_limit_bytes or self._default_memory_limit_bytes
        )

        command = [
            executable,
            "run",
            "--rm",
            "--interactive",
            "--name",
            container_name,
            "--pull=never",
            ("--network=bridge" if request.limits.network_access else "--network=none"),
            "--read-only",
            "--user",
            self._container_user,
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit",
            str(self._max_processes),
            "--cpus",
            str(self._cpus),
            "--memory",
            str(memory_limit),
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,nodev,size=67108864",
            "--mount",
            f"type=bind,src={workspace},dst=/workspace",
            "--workdir",
            "/workspace",
        ]

        for key, value in sorted(request.environment.items()):
            command.extend(["--env", f"{key}={value}"])

        command.extend([self._image, *request.command])
        return command

    @staticmethod
    async def _read_bounded(
        stream: asyncio.StreamReader,
        max_bytes: int,
    ) -> tuple[bytes, bool]:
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

    async def _remove_container(
        self,
        executable: str,
        container_name: str,
    ) -> None:
        """Force-remove a named container if it survived CLI termination."""
        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                "rm",
                "--force",
                container_name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            return

        try:
            await asyncio.wait_for(
                process.wait(),
                timeout=self._runtime_timeout_seconds,
            )
        except TimeoutError:
            process.kill()
            await process.wait()

    async def execute(self, request: SandboxRequest) -> SandboxResult:
        if not isinstance(request, SandboxRequest):
            raise TypeError("request must be a SandboxRequest instance.")

        if request.limits.cpu_time_seconds is not None:
            raise OCIExecutionError(
                "cpu_time_seconds is not supported by this backend. "
                "Use the backend CPU rate limit and execution timeout instead."
            )

        executable = self._resolve_executable()
        await self.check_available()

        workspace = self._validate_workspace(request.working_directory)
        container_name = f"agent-runtime-{uuid.uuid4().hex}"

        command = self._build_command(
            executable,
            request,
            workspace,
            container_name,
        )

        loop = asyncio.get_running_loop()
        started_at = loop.time()

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise OCIExecutionError(
                f"Failed to start the {self._runtime} container."
            ) from exc

        assert process.stdin is not None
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
            process.kill()
            await process.wait()
        except BaseException:
            if process.returncode is None:
                process.kill()
                await process.wait()
            raise
        finally:
            await stdin_task
            await self._remove_container(executable, container_name)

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

    @property
    def runtime(self) -> str:
        """Configured OCI runtime name."""
        return self._runtime

    @property
    def executable(self) -> str:
        """Configured OCI executable."""
        return self._executable

    @property
    def image(self) -> str:
        """Configured container image."""
        return self._image

    @property
    def container_user(self) -> str:
        """Configured container execution identity."""
        return self._container_user

    async def check_image_available(self) -> bool:
        """Check whether the configured image exists locally."""
        executable = self._resolve_executable()

        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                "image",
                "inspect",
                self._image,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise OCIUnavailableError(
                f"Unable to inspect the configured {self._runtime} image."
            ) from exc

        try:
            await asyncio.wait_for(
                process.communicate(),
                timeout=self._runtime_timeout_seconds,
            )
        except TimeoutError as exc:
            process.kill()
            await process.wait()
            raise OCIUnavailableError(
                f"{self._runtime} image inspection timed out."
            ) from exc

        return process.returncode == 0
