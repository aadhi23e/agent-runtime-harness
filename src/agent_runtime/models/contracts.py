"""Normalized contracts for model requests and responses."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from agent_runtime.context import Message, MessageRole

type JSONValue = (
    str | int | float | bool | None | list[JSONValue] | dict[str, JSONValue]
)


class FinishReason(StrEnum):
    """Normalized reasons why model generation stopped."""

    STOP = "stop"
    LENGTH = "length"
    TOOL_CALLS = "tool_calls"
    CONTENT_FILTER = "content_filter"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    """Provider-independent generation parameters."""

    temperature: float | None = None
    top_p: float | None = None
    max_output_tokens: int | None = None
    stop: tuple[str, ...] = ()
    seed: int | None = None

    def __post_init__(self) -> None:
        if self.temperature is not None and (not 0.0 <= self.temperature <= 2.0):
            raise ValueError("temperature must be between 0.0 and 2.0")

        if self.top_p is not None and not 0.0 <= self.top_p <= 1.0:
            raise ValueError("top_p must be between 0.0 and 1.0")

        if self.max_output_tokens is not None and self.max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be positive")

        if any(not item for item in self.stop):
            raise ValueError("stop sequences must not contain empty strings")


@dataclass(frozen=True, slots=True)
class ModelUsage:
    """Token usage reported by a model provider."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("input_tokens", self.input_tokens),
            ("output_tokens", self.output_tokens),
            ("total_tokens", self.total_tokens),
        ):
            if value is not None and value < 0:
                raise ValueError(f"{name} cannot be negative")

    @property
    def is_complete(self) -> bool:
        """Whether both input and output token counts are available."""

        return self.input_tokens is not None and self.output_tokens is not None


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A normalized request from a model to execute a tool."""

    id: str
    name: str
    arguments: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("tool call id must not be empty")

        if not self.name.strip():
            raise ValueError("tool call name must not be empty")

        if not isinstance(self.arguments, Mapping):
            raise TypeError("tool call arguments must be a mapping")


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Provider-independent description of an available model tool."""

    name: str
    description: str = ""
    parameters_schema: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("tool name must not be empty")

        if not isinstance(self.parameters_schema, Mapping):
            raise TypeError("parameters_schema must be a mapping")


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """Normalized request submitted to a model adapter."""

    model: str
    messages: Sequence[Message]
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    tools: Sequence[ToolDefinition] = ()

    def __post_init__(self) -> None:
        if not self.model.strip():
            raise ValueError("model must not be empty")

        normalized_messages = tuple(self.messages)
        normalized_tools = tuple(self.tools)

        if not normalized_messages:
            raise ValueError("messages must not be empty")

        if not all(isinstance(message, Message) for message in normalized_messages):
            raise TypeError("messages must contain Message instances")

        if not all(isinstance(tool, ToolDefinition) for tool in normalized_tools):
            raise TypeError("tools must contain ToolDefinition instances")

        if not isinstance(self.generation, GenerationConfig):
            raise TypeError("generation must be a GenerationConfig")

        object.__setattr__(self, "messages", normalized_messages)
        object.__setattr__(self, "tools", normalized_tools)


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """Normalized response returned by a model adapter."""

    provider: str
    model: str
    message: Message | None = None
    finish_reason: FinishReason = FinishReason.OTHER
    tool_calls: tuple[ToolCall, ...] = ()
    usage: ModelUsage | None = None

    def __post_init__(self) -> None:
        if not self.provider.strip():
            raise ValueError("provider must not be empty")

        if not self.model.strip():
            raise ValueError("model must not be empty")

        if self.message is None and not self.tool_calls:
            raise ValueError("model response must contain a message or tool calls")

        if self.message is not None and self.message.role != MessageRole.ASSISTANT:
            raise ValueError("model response message must have assistant role")

        if not all(isinstance(call, ToolCall) for call in self.tool_calls):
            raise TypeError("tool_calls must contain ToolCall instances")

        if self.usage is not None and not isinstance(self.usage, ModelUsage):
            raise TypeError("usage must be a ModelUsage instance")
