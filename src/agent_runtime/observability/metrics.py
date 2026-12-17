"""Normalized execution metric contracts."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelExecutionMetrics:
    """Metrics associated with one model invocation."""

    duration_ms: float
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    time_to_first_token_ms: float | None = None
    cost_usd: float | None = None


@dataclass(frozen=True, slots=True)
class ToolExecutionMetrics:
    """Metrics associated with one tool execution."""

    tool_call_id: str
    tool_name: str
    duration_ms: float
    success: bool
    error_type: str | None = None
