"""Tests for the tool registry."""

import pytest

from agent_runtime.models.contracts import ToolDefinition
from agent_runtime.tools import (
    ToolAlreadyRegisteredError,
    ToolNotFoundError,
    ToolRegistry,
)


def search_web(query: str) -> str:
    """Example search tool."""

    return f"Results for: {query}"


def calculate(expression: str) -> str:
    """Example calculation tool."""

    return f"Calculated: {expression}"


@pytest.fixture
def registry() -> ToolRegistry:
    return ToolRegistry()


def test_registry_starts_empty(registry: ToolRegistry) -> None:
    assert len(registry) == 0
    assert registry.list_tools() == ()
    assert registry.get_definitions() == ()


def test_register_tool(registry: ToolRegistry) -> None:
    definition = ToolDefinition(
        name="search_web",
        description="Search the web.",
    )

    tool = registry.register(definition, search_web)

    assert tool.name == "search_web"
    assert registry.get("search_web") is tool
    assert len(registry) == 1
    assert "search_web" in registry


def test_register_multiple_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolDefinition(name="search_web"),
        search_web,
    )
    registry.register(
        ToolDefinition(name="calculate"),
        calculate,
    )

    assert len(registry) == 2
    assert "search_web" in registry
    assert "calculate" in registry


def test_duplicate_registration_is_rejected(
    registry: ToolRegistry,
) -> None:
    definition = ToolDefinition(name="search_web")

    registry.register(definition, search_web)

    with pytest.raises(ToolAlreadyRegisteredError):
        registry.register(definition, search_web)

    assert len(registry) == 1


def test_get_unknown_tool_raises_error(
    registry: ToolRegistry,
) -> None:
    with pytest.raises(ToolNotFoundError, match="unknown"):
        registry.get("unknown")


def test_unregister_tool(registry: ToolRegistry) -> None:
    registry.register(
        ToolDefinition(name="search_web"),
        search_web,
    )

    removed = registry.unregister("search_web")

    assert removed.name == "search_web"
    assert len(registry) == 0
    assert "search_web" not in registry


def test_unregister_unknown_tool_raises_error(
    registry: ToolRegistry,
) -> None:
    with pytest.raises(ToolNotFoundError):
        registry.unregister("unknown")


def test_list_tools_preserves_registration_order(
    registry: ToolRegistry,
) -> None:
    registry.register(
        ToolDefinition(name="search_web"),
        search_web,
    )
    registry.register(
        ToolDefinition(name="calculate"),
        calculate,
    )

    tools = registry.list_tools()

    assert tuple(tool.name for tool in tools) == (
        "search_web",
        "calculate",
    )


def test_get_definitions_returns_model_definitions(
    registry: ToolRegistry,
) -> None:
    search_definition = ToolDefinition(
        name="search_web",
        description="Search the web.",
    )
    calculate_definition = ToolDefinition(
        name="calculate",
        description="Perform a calculation.",
    )

    registry.register(search_definition, search_web)
    registry.register(calculate_definition, calculate)

    definitions = registry.get_definitions()

    assert definitions == (
        search_definition,
        calculate_definition,
    )


@pytest.mark.parametrize("name", ["", "   "])
def test_get_rejects_empty_tool_name(
    registry: ToolRegistry,
    name: str,
) -> None:
    with pytest.raises(ValueError, match="Tool name"):
        registry.get(name)


@pytest.mark.parametrize("name", ["", "   "])
def test_unregister_rejects_empty_tool_name(
    registry: ToolRegistry,
    name: str,
) -> None:
    with pytest.raises(ValueError, match="Tool name"):
        registry.unregister(name)


def test_register_rejects_invalid_schema() -> None:
    from agent_runtime.tools import ToolSchemaError

    registry = ToolRegistry()

    definition = ToolDefinition(
        name="invalid_tool",
        description="A tool with an invalid schema.",
        parameters_schema={
            "type": "invalid",
        },
    )

    with pytest.raises(ToolSchemaError):
        registry.register(
            definition=definition,
            function=lambda: "result",
        )

    assert len(registry) == 0
