"""Validation for environment variables passed into sandboxed processes."""

from __future__ import annotations

import re
from collections.abc import Mapping

_ENVIRONMENT_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_MAX_ENVIRONMENT_VARIABLES = 128
_MAX_ENVIRONMENT_BYTES = 32_768

# Variables that can override the controlled execution environment or
# influence dynamic loaders, interpreters, shells, and runtime startup.
_BLOCKED_EXACT_NAMES = frozenset(
    {
        "PATH",
        "HOME",
        "IFS",
        "ENV",
        "BASH_ENV",
        "CDPATH",
        "GCONV_PATH",
        "GLIBC_TUNABLES",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONINSPECT",
        "PYTHONUSERBASE",
        "NODE_OPTIONS",
        "NODE_PATH",
        "PERL5OPT",
        "PERL5LIB",
        "RUBYOPT",
        "RUBYLIB",
        "JAVA_TOOL_OPTIONS",
        "JDK_JAVA_OPTIONS",
        "CLASSPATH",
    }
)

_BLOCKED_PREFIXES = (
    "LD_",
    "DYLD_",
)


def validate_sandbox_environment(
    environment: Mapping[str, str],
) -> dict[str, str]:
    """Validate and copy environment variables supplied to a sandbox.

    Reserved variables cannot override the backend's controlled environment.
    The returned dictionary is a defensive copy and contains only validated
    string keys and values.

    Raises:
        TypeError: If the environment is not a mapping.
        ValueError: If an entry is invalid, reserved, or exceeds limits.
    """
    if not isinstance(environment, Mapping):
        raise TypeError("environment must be a mapping of strings to strings.")

    if len(environment) > _MAX_ENVIRONMENT_VARIABLES:
        raise ValueError(
            f"environment cannot contain more than "
            f"{_MAX_ENVIRONMENT_VARIABLES} variables."
        )

    validated: dict[str, str] = {}
    total_bytes = 0

    for key, value in environment.items():
        if not isinstance(key, str) or not _ENVIRONMENT_KEY_PATTERN.fullmatch(key):
            raise ValueError(
                "Environment variable names must contain only letters, "
                "digits, and underscores, and cannot start with a digit."
            )

        if not isinstance(value, str) or "\x00" in value:
            raise ValueError(
                f"Environment variable {key!r} must have a valid string value."
            )

        normalized_key = key.upper()

        if normalized_key in _BLOCKED_EXACT_NAMES or normalized_key.startswith(
            _BLOCKED_PREFIXES
        ):
            raise ValueError(
                f"Environment variable {key!r} is reserved and cannot "
                "be overridden by a sandbox request."
            )

        total_bytes += len(key.encode("utf-8")) + len(value.encode("utf-8"))

        if total_bytes > _MAX_ENVIRONMENT_BYTES:
            raise ValueError(
                "The total sandbox environment size exceeds "
                f"{_MAX_ENVIRONMENT_BYTES} bytes."
            )

        validated[key] = value

    return validated
