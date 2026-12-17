"""Execute a command using the Linux Bubblewrap sandbox.

Run:
    uv run python examples/security/bubblewrap_sandbox.py
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_runtime.security.backend import (
    BubblewrapSandboxBackend,
    SandboxUnavailableError,
)
from agent_runtime.security.sandbox import SandboxRequest


async def main() -> None:
    """Run a command inside Bubblewrap."""
    backend = BubblewrapSandboxBackend()

    try:
        available = await backend.check_available()
    except SandboxUnavailableError as exc:
        print(f"Bubblewrap unavailable: {exc}")
        return

    print(f"Bubblewrap available: {available}")

    with TemporaryDirectory(prefix="agent-runtime-") as directory:
        workspace = Path(directory)

        request = SandboxRequest(
            request_id="bubblewrap-example",
            command=(
                "sh",
                "-c",
                "echo 'Hello from Bubblewrap' && pwd",
            ),
            working_directory=workspace,
        )

        result = await backend.execute(request)

        print("\n=== Sandbox Result ===")
        print("Exit code:", result.exit_code)
        print("Output:", result.stdout.decode(errors="replace"))
        print("Stderr:", result.stderr.decode(errors="replace"))
        print("Timed out:", result.timed_out)
        print("Output truncated:", result.stdout_truncated)

        if result.exit_code != 0:
            raise RuntimeError("Bubblewrap command execution failed.")


if __name__ == "__main__":
    asyncio.run(main())
