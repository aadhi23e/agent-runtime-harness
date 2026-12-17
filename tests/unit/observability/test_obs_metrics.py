"""Tests for normalized execution metric contracts."""

from agent_runtime.observability import (
    ModelExecutionMetrics,
    ToolExecutionMetrics,
)


def test_model_execution_metrics() -> None:
    metrics = ModelExecutionMetrics(
        duration_ms=125.5,
        provider="ollama",
        model="llama3.2:3b",
        input_tokens=100,
        output_tokens=40,
        total_tokens=140,
        time_to_first_token_ms=35.0,
        cost_usd=None,
    )

    assert metrics.duration_ms == 125.5
    assert metrics.provider == "ollama"
    assert metrics.model == "llama3.2:3b"
    assert metrics.input_tokens == 100
    assert metrics.output_tokens == 40
    assert metrics.total_tokens == 140
    assert metrics.time_to_first_token_ms == 35.0
    assert metrics.cost_usd is None


def test_tool_execution_metrics() -> None:
    metrics = ToolExecutionMetrics(
        tool_call_id="call-1",
        tool_name="calculator",
        duration_ms=8.5,
        success=False,
        error_type="ToolValidationError",
    )

    assert metrics.tool_call_id == "call-1"
    assert metrics.tool_name == "calculator"
    assert metrics.duration_ms == 8.5
    assert metrics.success is False
    assert metrics.error_type == "ToolValidationError"
