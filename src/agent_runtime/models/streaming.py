"""Normalized streaming event contracts for model providers."""

from dataclasses import dataclass
from enum import StrEnum

from agent_runtime.models.contracts import (
    CostBreakdown,
    FinishReason,
    ModelUsage,
    ToolCall,
)
from agent_runtime.models.metrics import ModelMetrics


class StreamEventType(StrEnum):
    """Types of normalized events emitted during model generation."""

    MESSAGE_START = "message_start"

    REASONING_STARTED = "reasoning_started"
    REASONING_SUMMARY_DELTA = "reasoning_summary_delta"
    REASONING_ENDED = "reasoning_ended"

    TEXT_DELTA = "text_delta"

    TOOL_CALL_DELTA = "tool_call_delta"
    TOOL_CALL_COMPLETE = "tool_call_complete"

    USAGE = "usage"
    METRICS = "metrics"
    COST = "cost"

    MESSAGE_END = "message_end"


@dataclass(frozen=True, slots=True)
class ModelStreamEvent:
    """A normalized event emitted during model generation.

    Reasoning lifecycle events contain no raw reasoning content.
    Only provider-supplied reasoning summaries may use the summary field.
    """

    type: StreamEventType

    text: str | None = None
    reasoning_summary: str | None = None

    tool_call_index: int | None = None
    tool_call_id: str | None = None
    tool_name: str | None = None
    tool_arguments_delta: str | None = None
    tool_call: ToolCall | None = None

    usage: ModelUsage | None = None
    metrics: ModelMetrics | None = None
    cost: CostBreakdown | None = None
    finish_reason: FinishReason | None = None

    def __post_init__(self) -> None:
        """Validate event payload types and required fields."""

        if not isinstance(self.type, StreamEventType):
            raise TypeError("type must be a StreamEventType")

        optional_string_fields = (
            "text",
            "reasoning_summary",
            "tool_call_id",
            "tool_name",
            "tool_arguments_delta",
        )

        for name in optional_string_fields:
            value = getattr(self, name)

            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a string or None")

        if self.tool_call_index is not None:
            if not isinstance(self.tool_call_index, int) or isinstance(
                self.tool_call_index, bool
            ):
                raise TypeError("tool_call_index must be an integer or None")

            if self.tool_call_index < 0:
                raise ValueError("tool_call_index cannot be negative")

        if self.usage is not None and not isinstance(self.usage, ModelUsage):
            raise TypeError("usage must be a ModelUsage instance")

        if self.metrics is not None and not isinstance(self.metrics, ModelMetrics):
            raise TypeError("metrics must be a ModelMetrics instance")

        if self.cost is not None and not isinstance(self.cost, CostBreakdown):
            raise TypeError("cost must be a CostBreakdown instance")

        if self.finish_reason is not None and not isinstance(
            self.finish_reason, FinishReason
        ):
            raise TypeError("finish_reason must be a FinishReason or None")

        if self.tool_call is not None and not isinstance(self.tool_call, ToolCall):
            raise TypeError("tool_call must be a ToolCall or None")

        if self.type == StreamEventType.TEXT_DELTA:
            if not self.text:
                raise ValueError("TEXT_DELTA requires non-empty text")

        elif self.type == StreamEventType.REASONING_SUMMARY_DELTA:
            if not self.reasoning_summary:
                raise ValueError("REASONING_SUMMARY_DELTA requires a non-empty summary")

        elif self.type == StreamEventType.TOOL_CALL_DELTA:
            if self.tool_call_index is None:
                raise ValueError(
                    "TOOL_CALL_DELTA requires a non-negative tool_call_index"
                )

            if all(
                value is None
                for value in (
                    self.tool_call_id,
                    self.tool_name,
                    self.tool_arguments_delta,
                )
            ):
                raise ValueError(
                    "TOOL_CALL_DELTA requires at least one partial tool-call field"
                )

        elif self.type == StreamEventType.TOOL_CALL_COMPLETE:
            if self.tool_call is None:
                raise ValueError("TOOL_CALL_COMPLETE requires a normalized ToolCall")

        elif self.type == StreamEventType.USAGE:
            if self.usage is None:
                raise ValueError("USAGE requires ModelUsage")

        elif self.type == StreamEventType.METRICS:
            if self.metrics is None:
                raise ValueError("METRICS requires ModelMetrics")

        elif self.type == StreamEventType.COST:
            if self.cost is None:
                raise ValueError("COST requires CostBreakdown")

        elif self.type == StreamEventType.MESSAGE_END:
            # None is permitted when the provider does not report a finish reason.
            pass

        # Reasoning lifecycle and MESSAGE_START events intentionally carry
        # no text payload. Provider-specific raw thinking must not be attached.
