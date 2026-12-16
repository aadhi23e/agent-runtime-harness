from __future__ import annotations

import subprocess
import sys

COMMANDS = [
    ["uv", "run", "ruff", "check", ".", "--fix"],
    ["uv", "run", "ruff", "format", "."],
]


def main() -> int:
    for command in COMMANDS:
        result = subprocess.run(command, check=False)

        if result.returncode != 0:
            return result.returncode

    return 0


# uv run python scripts/format.py
if __name__ == "__main__":
    sys.exit(main())
