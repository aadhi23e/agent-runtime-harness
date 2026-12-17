import asyncio

import pytest

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.tools import (
    ToolExecutionLimits,
    ToolExecutor,
    ToolRegistry,
)


def test_default_execution_limits() -> None:
    limits = ToolExecutionLimits()

    assert limits.timeout_seconds == 30.0
    assert limits.max_output_bytes == 1_048_576


def test_custom_execution_limits() -> None:
    limits = ToolExecutionLimits(
        timeout_seconds=5.0,
        max_output_bytes=2048,
    )

    assert limits.timeout_seconds == 5.0
    assert limits.max_output_bytes == 2048


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("inf"), float("nan"), True],
)
def test_invalid_timeout(timeout: object) -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        ToolExecutionLimits(timeout_seconds=timeout)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "max_output_bytes",
    [0, -1, 1.5, True],
)
def test_invalid_output_limit(max_output_bytes: object) -> None:
    with pytest.raises(ValueError, match="max_output_bytes"):
        ToolExecutionLimits(
            max_output_bytes=max_output_bytes  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_async_tool_timeout() -> None:
    registry = ToolRegistry()

    async def slow_tool() -> str:
        await asyncio.sleep(1)
        return "finished"

    registry.register(
        definition=ToolDefinition(
            name="slow_tool",
            description="A slow tool.",
            parameters_schema={"type": "object"},
        ),
        function=slow_tool,
    )

    executor = ToolExecutor(
        registry,
        limits=ToolExecutionLimits(timeout_seconds=0.05),
    )

    result = await executor.execute(
        ToolCall(id="call_timeout", name="slow_tool", arguments={})
    )

    assert result.success is False
    assert result.error_type == "ToolExecutionTimeoutError"
    assert "timeout" in result.error_message.lower()


@pytest.mark.asyncio
async def test_sync_tool_timeout() -> None:
    registry = ToolRegistry()

    def slow_tool() -> str:
        import time

        time.sleep(0.2)
        return "finished"

    registry.register(
        definition=ToolDefinition(
            name="slow_tool",
            description="A slow synchronous tool.",
            parameters_schema={"type": "object"},
        ),
        function=slow_tool,
    )

    executor = ToolExecutor(
        registry,
        limits=ToolExecutionLimits(timeout_seconds=0.05),
    )

    result = await executor.execute(
        ToolCall(id="call_sync_timeout", name="slow_tool", arguments={})
    )

    assert result.success is False
    assert result.error_type == "ToolExecutionTimeoutError"


@pytest.mark.asyncio
async def test_output_limit_exceeded() -> None:
    registry = ToolRegistry()

    def large_output() -> str:
        return "x" * 100

    registry.register(
        definition=ToolDefinition(
            name="large_output",
            description="Returns a large string.",
            parameters_schema={"type": "object"},
        ),
        function=large_output,
    )

    executor = ToolExecutor(
        registry,
        limits=ToolExecutionLimits(max_output_bytes=20),
    )

    result = await executor.execute(
        ToolCall(id="call_large", name="large_output", arguments={})
    )

    assert result.success is False
    assert result.error_type == "ToolOutputLimitError"
    assert "exceeds" in result.error_message


@pytest.mark.asyncio
async def test_output_within_limit() -> None:
    registry = ToolRegistry()

    def small_output() -> dict[str, str]:
        return {"status": "ok"}

    registry.register(
        definition=ToolDefinition(
            name="small_output",
            description="Returns a small result.",
            parameters_schema={"type": "object"},
        ),
        function=small_output,
    )

    executor = ToolExecutor(
        registry,
        limits=ToolExecutionLimits(max_output_bytes=100),
    )

    result = await executor.execute(
        ToolCall(id="call_small", name="small_output", arguments={})
    )

    assert result.success is True
    assert result.result == {"status": "ok"}


@pytest.mark.asyncio
async def test_non_json_serializable_output() -> None:
    registry = ToolRegistry()

    def invalid_output() -> set[str]:
        return {"not", "json"}

    registry.register(
        definition=ToolDefinition(
            name="invalid_output",
            description="Returns a non-JSON value.",
            parameters_schema={"type": "object"},
        ),
        function=invalid_output,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(id="call_invalid", name="invalid_output", arguments={})
    )

    assert result.success is False
    assert result.error_type == "ToolOutputSerializationError"


@pytest.mark.asyncio
async def test_non_finite_output_is_rejected() -> None:
    registry = ToolRegistry()

    def invalid_output() -> float:
        return float("nan")

    registry.register(
        definition=ToolDefinition(
            name="invalid_output",
            description="Returns a non-finite number.",
            parameters_schema={"type": "object"},
        ),
        function=invalid_output,
    )

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(id="call_nan", name="invalid_output", arguments={})
    )

    assert result.success is False
    assert result.error_type == "ToolOutputSerializationError"
