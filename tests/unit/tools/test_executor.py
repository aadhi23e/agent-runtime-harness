"""Tests for the Tool Executor."""

import pytest

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.tools import (
    ToolExecutor,
    ToolRegistry,
)


@pytest.fixture
def registry() -> ToolRegistry:
    registry = ToolRegistry()

    registry.register(
        definition=ToolDefinition(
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
        ),
        function=lambda query: f"Found results for: {query}",
    )

    return registry


@pytest.fixture
def executor(registry: ToolRegistry) -> ToolExecutor:
    return ToolExecutor(registry)


@pytest.mark.asyncio
async def test_execute_sync_tool(
    executor: ToolExecutor,
) -> None:
    tool_call = ToolCall(
        id="call_001",
        name="search_web",
        arguments={"query": "AI agents"},
    )

    result = await executor.execute(tool_call)

    assert result.success is True
    assert result.call_id == "call_001"
    assert result.tool_name == "search_web"
    assert result.result == "Found results for: AI agents"
    assert result.error_type is None
    assert result.error_message is None
    assert result.duration_ms >= 0


@pytest.mark.asyncio
async def test_execute_async_tool() -> None:
    registry = ToolRegistry()

    async def async_search(query: str) -> str:
        return f"Async results for: {query}"

    registry.register(
        definition=ToolDefinition(
            name="async_search",
            description="An asynchronous search tool.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        ),
        function=async_search,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call_002",
            name="async_search",
            arguments={"query": "Python"},
        )
    )

    assert result.success is True
    assert result.result == "Async results for: Python"


@pytest.mark.asyncio
async def test_execute_missing_tool(
    executor: ToolExecutor,
) -> None:
    result = await executor.execute(
        ToolCall(
            id="call_003",
            name="unknown_tool",
            arguments={},
        )
    )

    assert result.success is False
    assert result.error_type == "ToolNotFoundError"
    assert "unknown_tool" in result.error_message


@pytest.mark.asyncio
async def test_execute_invalid_arguments(
    executor: ToolExecutor,
) -> None:
    result = await executor.execute(
        ToolCall(
            id="call_004",
            name="search_web",
            arguments={"query": 123},
        )
    )

    assert result.success is False
    assert result.error_type == "ToolArgumentValidationError"
    assert result.error_message is not None


@pytest.mark.asyncio
async def test_execute_tool_function_error() -> None:
    registry = ToolRegistry()

    def failing_tool(query: str) -> str:
        raise RuntimeError("Search service unavailable")

    registry.register(
        definition=ToolDefinition(
            name="failing_search",
            description="A tool that fails.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        ),
        function=failing_tool,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call_005",
            name="failing_search",
            arguments={"query": "AI"},
        )
    )

    assert result.success is False
    assert result.error_type == "RuntimeError"
    assert result.error_message == "Search service unavailable"


@pytest.mark.asyncio
async def test_execute_async_tool_function_error() -> None:
    registry = ToolRegistry()

    async def failing_tool(query: str) -> str:
        raise RuntimeError("Async service unavailable")

    registry.register(
        definition=ToolDefinition(
            name="failing_async",
            description="An asynchronous tool that fails.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        ),
        function=failing_tool,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call_006",
            name="failing_async",
            arguments={"query": "AI"},
        )
    )

    assert result.success is False
    assert result.error_type == "RuntimeError"
    assert result.error_message == "Async service unavailable"


@pytest.mark.asyncio
async def test_execute_preserves_structured_result() -> None:
    registry = ToolRegistry()

    def get_weather(city: str) -> dict[str, object]:
        return {
            "city": city,
            "temperature": 28,
            "unit": "C",
        }

    registry.register(
        definition=ToolDefinition(
            name="get_weather",
            description="Get weather information.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "city": {"type": "string"},
                },
                "required": ["city"],
            },
        ),
        function=get_weather,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call_007",
            name="get_weather",
            arguments={"city": "Chennai"},
        )
    )

    assert result.success is True
    assert result.result == {
        "city": "Chennai",
        "temperature": 28,
        "unit": "C",
    }
