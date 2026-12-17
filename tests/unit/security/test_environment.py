"""Tests for sandbox environment validation."""

import pytest

from agent_runtime.security.environment import validate_sandbox_environment
from agent_runtime.security.sandbox import SandboxRequest


@pytest.mark.parametrize(
    "name",
    [
        "PATH",
        "HOME",
        "IFS",
        "PYTHONPATH",
        "PYTHONHOME",
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "DYLD_INSERT_LIBRARIES",
        "NODE_OPTIONS",
        "BASH_ENV",
    ],
)
def test_reserved_environment_variables_are_rejected(name: str) -> None:
    with pytest.raises(ValueError, match="reserved"):
        validate_sandbox_environment({name: "unsafe-value"})


def test_environment_variable_names_are_case_insensitive_for_reserved_names() -> None:
    with pytest.raises(ValueError, match="reserved"):
        validate_sandbox_environment({"path": "/tmp/unsafe"})


def test_valid_environment_is_preserved() -> None:
    environment = {
        "APP_MODE": "development",
        "API_ENDPOINT": "http://localhost:8000",
        "FEATURE_ENABLED": "true",
    }
    environment={
        "APP_MODE": "production",
        "LOG_LEVEL": "INFO",
        }

    assert validate_sandbox_environment(environment) == environment


def test_environment_is_copied() -> None:
    original = {"APP_MODE": "test"}

    validated = validate_sandbox_environment(original)
    original["APP_MODE"] = "production"

    assert validated["APP_MODE"] == "test"


@pytest.mark.parametrize(
    "environment",
    [
        {"1INVALID": "value"},
        {"INVALID-NAME": "value"},
        {"INVALID.NAME": "value"},
        {"INVALID=NAME": "value"},
        {"APP_MODE": "invalid\x00value"},
        {"APP_MODE": 123},
    ],
)
def test_invalid_environment_entries_are_rejected(
    environment: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        validate_sandbox_environment(environment)


def test_non_mapping_environment_is_rejected() -> None:
    with pytest.raises(TypeError, match="mapping"):
        validate_sandbox_environment(None)  # type: ignore[arg-type]


def test_environment_variable_count_is_limited() -> None:
    environment = {f"APP_{index}": "value" for index in range(129)}

    with pytest.raises(ValueError, match="more than"):
        validate_sandbox_environment(environment)


def test_total_environment_size_is_limited() -> None:
    environment = {"APP_DATA": "x" * 32_768}

    with pytest.raises(ValueError, match="total sandbox environment size"):
        validate_sandbox_environment(environment)


def test_sandbox_request_rejects_reserved_environment_variables(
    tmp_path,
) -> None:
    with pytest.raises(ValueError, match="reserved"):
        SandboxRequest(
            request_id="invalid-environment",
            command=("echo", "hello"),
            working_directory=tmp_path,
            environment={"LD_PRELOAD": "/tmp/payload.so"},
        )


def test_sandbox_request_freezes_validated_environment(tmp_path) -> None:
    original = {"APP_MODE": "test"}

    request = SandboxRequest(
        request_id="valid-environment",
        command=("echo", "hello"),
        working_directory=tmp_path,
        environment=original,
    )

    original["APP_MODE"] = "changed"

    assert request.environment["APP_MODE"] == "test"

    with pytest.raises(TypeError):
        request.environment["APP_MODE"] = "changed"  # type: ignore[index]
