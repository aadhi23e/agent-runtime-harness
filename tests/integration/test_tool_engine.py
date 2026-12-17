"""Integration tests for the Model Layer and Tool Engine."""

import pytest

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.tools import (
    ToolExecutionResult,
    ToolExecutor,
    ToolRegistry,
)


def search_web(query: str) -> dict[str, object]:
    return {
        "query": query,
        "results": [
            {"title": "Introduction to AI Agents"},
            {"title": "Agent Runtime Architecture"},
        ],
    }


@pytest.fixture
def registry() -> ToolRegistry:
    registry = ToolRegistry()

    registry.register(
        definition=ToolDefinition(
            name="search_web",
            description="Search the web for information.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        ),
        function=search_web,
    )

    return registry


@pytest.mark.asyncio
async def test_model_tool_call_executes_through_tool_engine(
    registry: ToolRegistry,
) -> None:
    # The Model Layer receives the registered tool definitions.
    model_tools = registry.get_definitions()

    assert len(model_tools) == 1
    assert model_tools[0].name == "search_web"

    # Simulate a normalized tool call returned by a model adapter.
    tool_call = ToolCall(
        id="call_integration_001",
        name="search_web",
        arguments={"query": "AI agent engineering"},
    )

    executor = ToolExecutor(registry)
    result = await executor.execute(tool_call)

    assert isinstance(result, ToolExecutionResult)
    assert result.success is True
    assert result.call_id == tool_call.id
    assert result.tool_name == tool_call.name
    assert result.result == {
        "query": "AI agent engineering",
        "results": [
            {"title": "Introduction to AI Agents"},
            {"title": "Agent Runtime Architecture"},
        ],
    }


@pytest.mark.asyncio
async def test_model_tool_call_with_invalid_arguments_is_rejected(
    registry: ToolRegistry,
) -> None:
    tool_call = ToolCall(
        id="call_integration_002",
        name="search_web",
        arguments={"query": 123},
    )

    result = await ToolExecutor(registry).execute(tool_call)

    assert result.success is False
    assert result.error_type == "ToolArgumentValidationError"


@pytest.mark.asyncio
async def test_unknown_model_tool_call_is_rejected(
    registry: ToolRegistry,
) -> None:
    tool_call = ToolCall(
        id="call_integration_003",
        name="unknown_tool",
        arguments={},
    )

    result = await ToolExecutor(registry).execute(tool_call)

    assert result.success is False
    assert result.error_type == "ToolNotFoundError"
