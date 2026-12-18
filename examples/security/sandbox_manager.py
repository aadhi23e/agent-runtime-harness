"""Execute a command through the sandbox manager."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_runtime.security import (
    BubblewrapSandboxBackend,
    OCIContainerBackend,
    SandboxManager,
    SandboxRequest,
)


async def main() -> None:
    manager = SandboxManager(
        bubblewrap_backend=BubblewrapSandboxBackend(),
        oci_backend=OCIContainerBackend(
            image="python:3.14-slim",
            runtime="docker",
        ),
    )

    kind, _ = await manager.select_backend()
    print(f"Selected backend: {kind.value}")

    with TemporaryDirectory(prefix="sandbox-manager-") as directory:
        workspace = Path(directory)

        request = SandboxRequest(
            request_id="sandbox-manager-example",
            command=(
                "python3",
                "-c",
                "print('Hello from SandboxManager')",
            ),
            working_directory=workspace,
        )

        result = await manager.execute(request)

        print("\n=== Sandbox Result ===")
        print(f"Exit code: {result.exit_code}")
        print(f"Output: {result.stdout.decode(errors='replace')}")
        print(f"Stderr: {result.stderr.decode(errors='replace')}")
        print(f"Timed out: {result.timed_out}")

        if result.exit_code != 0 or result.timed_out:
            raise RuntimeError("Sandbox execution failed")


if __name__ == "__main__":
    asyncio.run(main())
