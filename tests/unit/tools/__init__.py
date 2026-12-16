"""Tests for executable tool contracts."""

from collections.abc import Callable

import pytest

from agent_runtime.models.contracts import ToolDefinition
from agent_runtime.tools import RegisteredTool


def search_web(query: str) -> str:
    """Example synchronous tool."""

    return f"Results for: {query}"


def test_create_registered_tool() -> None:
    definition = ToolDefinition(
        name="search_web",
        description="Search the web.",
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
        },
    )

    tool = RegisteredTool(
        definition=definition,
        function=search_web,
    )

    assert tool.definition is definition
    assert tool.function is search_web
    assert tool.name == "search_web"


def test_registered_tool_accepts_callable() -> None:
    async def async_tool() -> str:
        return "async result"

    definition = ToolDefinition(name="async_tool")

    tool = RegisteredTool(
        definition=definition,
        function=async_tool,
    )

    assert tool.function is async_tool


def test_registered_tool_rejects_invalid_definition() -> None:
    with pytest.raises(TypeError, match="ToolDefinition"):
        RegisteredTool(
            definition="search_web",  # type: ignore[arg-type]
            function=search_web,
        )


def test_registered_tool_rejects_non_callable() -> None:
    with pytest.raises(TypeError, match="callable"):
        RegisteredTool(
            definition=ToolDefinition(name="invalid_tool"),
            function="not callable",  # type: ignore[arg-type]
        )


def test_registered_tool_function_is_callable() -> None:
    tool = RegisteredTool(
        definition=ToolDefinition(name="search_web"),
        function=search_web,
    )

    function: Callable[..., object] = tool.function

    assert function(query="agents") == "Results for: agents"
