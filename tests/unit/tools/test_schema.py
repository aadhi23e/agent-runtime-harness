"""Tests for tool JSON Schema validation."""

import pytest

from agent_runtime.models import ToolDefinition
from agent_runtime.tools import (
    ToolArgumentValidationError,
    ToolArgumentValidator,
    ToolSchemaError,
)


@pytest.fixture
def validator() -> ToolArgumentValidator:
    return ToolArgumentValidator()


@pytest.fixture
def search_definition() -> ToolDefinition:
    return ToolDefinition(
        name="search_web",
        description="Search the web.",
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    )


def test_validate_valid_schema(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    validator.validate_schema(search_definition)


def test_validate_invalid_schema(
    validator: ToolArgumentValidator,
) -> None:
    definition = ToolDefinition(
        name="invalid_tool",
        description="A tool with an invalid schema.",
        parameters_schema={
            "type": "invalid",
        },
    )

    with pytest.raises(ToolSchemaError):
        validator.validate_schema(definition)


def test_validate_valid_arguments(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    arguments = {"query": "AI agents"}

    result = validator.validate_arguments(search_definition, arguments)

    assert result == arguments
    assert isinstance(result, dict)


def test_validate_missing_required_argument(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    with pytest.raises(ToolArgumentValidationError, match="query"):
        validator.validate_arguments(search_definition, {})


def test_validate_wrong_argument_type(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    with pytest.raises(ToolArgumentValidationError, match="string"):
        validator.validate_arguments(
            search_definition,
            {"query": 123},
        )


def test_validate_unexpected_argument(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    with pytest.raises(ToolArgumentValidationError):
        validator.validate_arguments(
            search_definition,
            {
                "query": "AI agents",
                "unexpected": "value",
            },
        )


def test_validate_multiple_arguments(
    validator: ToolArgumentValidator,
) -> None:
    definition = ToolDefinition(
        name="calculate",
        description="Calculate two numbers.",
        parameters_schema={
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    )

    result = validator.validate_arguments(
        definition,
        {"a": 10, "b": 20},
    )

    assert result == {"a": 10, "b": 20}


def test_validate_arguments_rejects_non_mapping(
    validator: ToolArgumentValidator,
    search_definition: ToolDefinition,
) -> None:
    with pytest.raises(TypeError, match="mapping"):
        validator.validate_arguments(
            search_definition,
            ["AI agents"],  # type: ignore[arg-type]
        )
