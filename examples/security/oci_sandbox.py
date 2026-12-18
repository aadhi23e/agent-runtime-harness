"""Execute a command using the OCI container sandbox.

Run:
    uv run python examples/security/oci_sandbox.py

Prerequisites:
    - Docker or Podman is installed and running.
    - The configured image is already available locally.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_runtime.security import (
    OCIContainerBackend,
    SandboxBackendStatus,
    inspect_oci_backend,
)
from agent_runtime.security.sandbox import SandboxRequest


async def main() -> None:
    """Run a command inside an OCI container."""
    backend = OCIContainerBackend(
        image="python:3.14-slim",
        runtime="docker",
    )

    readiness = await inspect_oci_backend(backend)

    print("=== OCI Backend Readiness ===")
    print("Backend:", readiness.kind.value)
    print("Status:", readiness.status.value)
    print("Ready:", readiness.ready)

    if readiness.message:
        print("Message:", readiness.message)

    if readiness.status != SandboxBackendStatus.READY:
        raise RuntimeError(
            "OCI backend is not ready. Check the runtime and local image."
        )

    with TemporaryDirectory(prefix="agent-runtime-") as directory:
        workspace = Path(directory)

        request = SandboxRequest(
            request_id="oci-example",
            command=(
                "python",
                "-c",
                "import os; "
                "print('Hello from an isolated OCI container'); "
                "print('APP_MODE=' + os.environ.get('APP_MODE', '')); "
                "print('WORKSPACE=' + os.getcwd())",
            ),
            working_directory=workspace,
            environment={
                "APP_MODE": "development",
                "LOG_LEVEL": "DEBUG",
            },
        )
        result = await backend.execute(request)

        print("\n=== Sandbox Result ===")
        print("Exit code:", result.exit_code)
        print("Output:", result.stdout.decode(errors="replace"))
        print("Stderr:", result.stderr.decode(errors="replace"))
        print("Timed out:", result.timed_out)
        print("Stdout truncated:", result.stdout_truncated)
        print("Stderr truncated:", result.stderr_truncated)

        if result.exit_code != 0 or result.timed_out:
            raise RuntimeError("OCI sandbox execution failed.")


if __name__ == "__main__":
    asyncio.run(main())
