from __future__ import annotations

import subprocess
import sys

CHECKS: list[tuple[str, list[str]]] = [
    ("Ruff lint", ["uv", "run", "ruff", "check", "."]),
    ("Ruff format", ["uv", "run", "ruff", "format", "--check", "."]),
    ("Pytest", ["uv", "run", "pytest"]),
]


def run_check(name: str, command: list[str]) -> bool:
    print(f"\n{'=' * 60}")
    print(f"Running: {name}")
    print(f"{'=' * 60}\n")

    result = subprocess.run(command, check=False)

    if result.returncode != 0:
        print(f"\nFAILED: {name}")
        return False

    print(f"\nPASSED: {name}")
    return True


def main() -> int:
    print("\nAgent Runtime Harness — Quality Checks")

    for name, command in CHECKS:
        if not run_check(name, command):
            print("\nQuality checks failed.")
            return 1

    print("\n" + "=" * 60)
    print("ALL QUALITY CHECKS PASSED")
    print("=" * 60)

    return 0


# uv run python scripts/check.py
if __name__ == "__main__":
    sys.exit(main())
