"""Normalized streaming event contracts for model providers."""

from dataclasses import dataclass
from enum import StrEnum

from agent_runtime.models.contracts import FinishReason, ModelUsage, ToolCall


class StreamEventType(StrEnum):
    """Types of normalized model streaming events."""

    MESSAGE_START = "message_start"
    TEXT_DELTA = "text_delta"
    REASONING_SUMMARY_DELTA = "reasoning_summary_delta"
    TOOL_CALL_DELTA = "tool_call_delta"
    TOOL_CALL_COMPLETE = "tool_call_complete"
    USAGE = "usage"
    MESSAGE_END = "message_end"


@dataclass(frozen=True, slots=True)
class ModelStreamEvent:
    """A normalized event emitted during model generation."""

    type: StreamEventType

    text: str | None = None
    reasoning_summary: str | None = None

    tool_call_index: int | None = None
    tool_call_id: str | None = None
    tool_name: str | None = None
    tool_arguments_delta: str | None = None
    tool_call: ToolCall | None = None

    usage: ModelUsage | None = None
    finish_reason: FinishReason | None = None

    def __post_init__(self) -> None:
        """Validate event-specific payload fields."""

        if not isinstance(self.type, StreamEventType):
            raise TypeError("type must be a StreamEventType")

        if self.type == StreamEventType.TEXT_DELTA:
            if not isinstance(self.text, str) or not self.text:
                raise ValueError("TEXT_DELTA requires non-empty text")

        elif self.type == StreamEventType.REASONING_SUMMARY_DELTA:
            if (
                not isinstance(self.reasoning_summary, str)
                or not self.reasoning_summary
            ):
                raise ValueError("REASONING_SUMMARY_DELTA requires a non-empty summary")

        elif self.type == StreamEventType.TOOL_CALL_DELTA:
            if self.tool_call_index is None or self.tool_call_index < 0:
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
            if not isinstance(self.tool_call, ToolCall):
                raise ValueError("TOOL_CALL_COMPLETE requires a normalized ToolCall")

        elif self.type == StreamEventType.USAGE:
            if not isinstance(self.usage, ModelUsage):
                raise ValueError("USAGE requires ModelUsage")

        elif self.type == StreamEventType.MESSAGE_END:
            if self.finish_reason is not None and not isinstance(
                self.finish_reason, FinishReason
            ):
                raise TypeError("finish_reason must be a FinishReason")
