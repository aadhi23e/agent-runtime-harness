"""Tests for normalized model streaming contracts."""

import pytest

from agent_runtime.models.contracts import (
    FinishReason,
    ModelUsage,
    ToolCall,
)
from agent_runtime.models.streaming import (
    ModelStreamEvent,
    StreamEventType,
)


def test_create_message_start_event() -> None:
    event = ModelStreamEvent(type=StreamEventType.MESSAGE_START)

    assert event.type == StreamEventType.MESSAGE_START


def test_create_text_delta_event() -> None:
    event = ModelStreamEvent(
        type=StreamEventType.TEXT_DELTA,
        text="Hello",
    )

    assert event.text == "Hello"


def test_text_delta_requires_non_empty_text() -> None:
    with pytest.raises(ValueError, match="TEXT_DELTA"):
        ModelStreamEvent(
            type=StreamEventType.TEXT_DELTA,
            text="",
        )


def test_create_reasoning_summary_event() -> None:
    event = ModelStreamEvent(
        type=StreamEventType.REASONING_SUMMARY_DELTA,
        reasoning_summary="Reviewing the available information.",
    )

    assert event.reasoning_summary == "Reviewing the available information."


def test_create_tool_call_delta_event() -> None:
    event = ModelStreamEvent(
        type=StreamEventType.TOOL_CALL_DELTA,
        tool_call_index=0,
        tool_name="calculator",
    )

    assert event.tool_call_index == 0
    assert event.tool_name == "calculator"


def test_tool_call_delta_requires_index() -> None:
    with pytest.raises(ValueError, match="tool_call_index"):
        ModelStreamEvent(
            type=StreamEventType.TOOL_CALL_DELTA,
            tool_name="calculator",
        )


def test_tool_call_delta_requires_partial_data() -> None:
    with pytest.raises(ValueError, match="partial tool-call field"):
        ModelStreamEvent(
            type=StreamEventType.TOOL_CALL_DELTA,
            tool_call_index=0,
        )


def test_create_tool_call_complete_event() -> None:
    tool_call = ToolCall(
        id="call_123",
        name="calculator",
        arguments={"expression": "2 + 2"},
    )

    event = ModelStreamEvent(
        type=StreamEventType.TOOL_CALL_COMPLETE,
        tool_call=tool_call,
    )

    assert event.tool_call == tool_call


def test_tool_call_complete_requires_tool_call() -> None:
    with pytest.raises(ValueError, match="ToolCall"):
        ModelStreamEvent(
            type=StreamEventType.TOOL_CALL_COMPLETE,
        )


def test_create_usage_event() -> None:
    usage = ModelUsage(
        input_tokens=10,
        output_tokens=20,
        total_tokens=30,
    )

    event = ModelStreamEvent(
        type=StreamEventType.USAGE,
        usage=usage,
    )

    assert event.usage == usage


def test_usage_event_requires_usage() -> None:
    with pytest.raises(ValueError, match="ModelUsage"):
        ModelStreamEvent(type=StreamEventType.USAGE)


def test_create_message_end_event() -> None:
    event = ModelStreamEvent(
        type=StreamEventType.MESSAGE_END,
        finish_reason=FinishReason.STOP,
    )

    assert event.finish_reason == FinishReason.STOP


def test_message_end_accepts_unknown_finish_reason() -> None:
    event = ModelStreamEvent(type=StreamEventType.MESSAGE_END)

    assert event.finish_reason is None


def test_create_metrics_event() -> None:
    from agent_runtime.models.metrics import ModelMetrics

    metrics = ModelMetrics(
        total_duration=2.5,
        output_tokens_per_second=35.0,
    )

    event = ModelStreamEvent(
        type=StreamEventType.METRICS,
        metrics=metrics,
    )

    assert event.metrics == metrics


def test_metrics_event_requires_metrics() -> None:
    with pytest.raises(ValueError, match="ModelMetrics"):
        ModelStreamEvent(type=StreamEventType.METRICS)
