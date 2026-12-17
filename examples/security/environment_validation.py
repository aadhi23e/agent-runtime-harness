"""Demonstrate secure environment validation for sandbox requests.

Run:
    uv run python examples/security/environment_validation.py
"""

from __future__ import annotations

from pathlib import Path

from agent_runtime.security.environment import validate_sandbox_environment
from agent_runtime.security.sandbox import SandboxRequest


def main() -> None:
    print("=== Sandbox Environment Validation ===")

    # Application-specific variables are allowed.
    environment = {
        "APP_MODE": "production",
        "LOG_LEVEL": "INFO",
        "FEATURE_ENABLED": "true",
    }

    validated = validate_sandbox_environment(environment)

    print("\nValidated environment:")
    for key, value in validated.items():
        print(f"  {key}={value}")

    # SandboxRequest validates and freezes its environment.
    request = SandboxRequest(
        request_id="environment-demo",
        command=("python3", "-c", "print('Sandbox environment OK')"),
        working_directory=Path.cwd(),
        environment=environment,
    )

    print("\nSandbox request created successfully.")
    print(f"  Request ID: {request.request_id}")
    print(f"  Command: {' '.join(request.command)}")
    print(f"  Environment variables: {len(request.environment)}")

    # Reserved variables are rejected.
    print("\n=== Reserved Variable Rejection ===")

    unsafe_environment = {
        "APP_MODE": "production",
        "LD_PRELOAD": "/tmp/untrusted.so",
    }

    try:
        validate_sandbox_environment(unsafe_environment)
    except ValueError as exc:
        print(f"Rejected as expected: {exc}")
    else:
        raise RuntimeError("Unsafe environment was unexpectedly accepted.")

    print("\nEnvironment validation smoke test passed.")


if __name__ == "__main__":
    main()
