"""Inspect sandbox backend readiness and capabilities.

Run:
    uv run python examples/security/sandbox_readiness.py
"""

from __future__ import annotations

import asyncio
from dataclasses import fields

from agent_runtime.security import (
    OCIContainerBackend,
    inspect_bubblewrap_backend,
    inspect_oci_backend,
)


def print_readiness(result: object) -> None:
    """Display a backend readiness report."""
    print(f"\nBackend: {result.kind.value}")
    print(f"Status: {result.status.value}")
    print(f"Ready: {result.ready}")
    print(f"Executable: {result.executable_path}")

    if result.message:
        print(f"Message: {result.message}")

    print("\nCapabilities:")

    for name in result.capabilities.__dataclass_fields__:
        supported = getattr(result.capabilities, name)
        print(f"  {name}: {'yes' if supported else 'no'}")


async def main() -> None:
    """Inspect the available sandbox backends."""
    print("=== Sandbox Backend Readiness ===")

    bubblewrap = await inspect_bubblewrap_backend()

    oci = await inspect_oci_backend(
        OCIContainerBackend(
            image="python:3.14-slim",
            runtime="docker",
        )
    )

    print_readiness(bubblewrap)
    print_readiness(oci)


if __name__ == "__main__":
    asyncio.run(main())
