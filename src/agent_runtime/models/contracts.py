"""Normalized contracts for model requests and responses."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite

from agent_runtime.context import Message, MessageRole
from agent_runtime.models.metrics import ModelMetrics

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
        for name, value, minimum, maximum in (
            ("temperature", self.temperature, 0.0, 2.0),
            ("top_p", self.top_p, 0.0, 1.0),
        ):
            if value is not None:
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise TypeError(f"{name} must be a number or None")

                if not isfinite(value) or not minimum <= value <= maximum:
                    raise ValueError(f"{name} must be between {minimum} and {maximum}")

        if self.max_output_tokens is not None:
            if not isinstance(self.max_output_tokens, int) or isinstance(
                self.max_output_tokens, bool
            ):
                raise TypeError("max_output_tokens must be an integer or None")

            if self.max_output_tokens <= 0:
                raise ValueError("max_output_tokens must be positive")

        if isinstance(self.stop, str):
            raise TypeError("stop must be a sequence of strings, not a string")

        if not isinstance(self.stop, tuple):
            object.__setattr__(self, "stop", tuple(self.stop))

        if not all(isinstance(item, str) and item for item in self.stop):
            raise ValueError("stop sequences must be non-empty strings")

        if self.seed is not None:
            if not isinstance(self.seed, int) or isinstance(self.seed, bool):
                raise TypeError("seed must be an integer or None")


@dataclass(frozen=True, slots=True)
class ReasoningConfig:
    """Provider-independent reasoning configuration.

    These fields express SDK-level intent. Each adapter translates them
    into the settings supported by its provider and model.

    This configuration never requests or exposes raw private chain-of-thought.
    """

    enabled: bool | None = None
    effort: str | None = None
    include_summary: bool = False

    def __post_init__(self) -> None:
        if self.enabled is not None and not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a boolean or None")

        if self.effort is not None:
            if not isinstance(self.effort, str):
                raise TypeError("effort must be a string or None")

            if not self.effort.strip():
                raise ValueError("effort must not be empty")

        if not isinstance(self.include_summary, bool):
            raise TypeError("include_summary must be a boolean")

        if self.enabled is False and self.effort is not None:
            raise ValueError("effort cannot be set when reasoning is disabled")


@dataclass(frozen=True, slots=True)
class ModelUsage:
    """Token usage reported by a model provider.

    Counts are preserved as reported by the provider. The SDK does not
    recalculate total_tokens or assume that token categories are disjoint.
    """

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None

    reasoning_tokens: int | None = None
    cached_input_tokens: int | None = None
    tool_input_tokens: int | None = None

    provider_metadata: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        token_fields = (
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "reasoning_tokens",
            "cached_input_tokens",
            "tool_input_tokens",
        )

        for name in token_fields:
            value = getattr(self, name)

            if value is None:
                continue

            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"{name} must be an integer or None")

            if value < 0:
                raise ValueError(f"{name} cannot be negative")

        if not isinstance(self.provider_metadata, Mapping):
            raise TypeError("provider_metadata must be a mapping")

    @property
    def is_complete(self) -> bool:
        """Whether both input and output token counts are available."""

        return self.input_tokens is not None and self.output_tokens is not None

    @property
    def has_any_usage(self) -> bool:
        """Whether at least one standard token count is available."""

        return any(
            getattr(self, name) is not None
            for name in (
                "input_tokens",
                "output_tokens",
                "total_tokens",
                "reasoning_tokens",
                "cached_input_tokens",
                "tool_input_tokens",
            )
        )


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    """Actual or estimated monetary cost for a model operation.

    The pricing component calculates estimates. Provider adapters should
    only populate this when the provider supplies an actual cost.
    """

    total_cost: float
    currency: str

    input_cost: float | None = None
    cached_input_cost: float | None = None
    output_cost: float | None = None
    reasoning_cost: float | None = None

    is_estimate: bool = True

    def __post_init__(self) -> None:
        cost_fields = (
            "total_cost",
            "input_cost",
            "cached_input_cost",
            "output_cost",
            "reasoning_cost",
        )

        for name in cost_fields:
            value = getattr(self, name)

            if value is None:
                continue

            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise TypeError(f"{name} must be a number or None")

            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")

        if not isinstance(self.currency, str):
            raise TypeError("currency must be a string")

        if len(self.currency.strip()) != 3:
            raise ValueError("currency must be a three-letter currency code")

        object.__setattr__(self, "currency", self.currency.strip().upper())

        if not isinstance(self.is_estimate, bool):
            raise TypeError("is_estimate must be a boolean")


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A normalized request from a model to execute a tool."""

    id: str
    name: str
    arguments: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("tool call id must not be empty")

        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("tool name must not be empty")

        if not isinstance(self.arguments, Mapping):
            raise TypeError("tool call arguments must be a mapping")


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Provider-independent description of an available model tool."""

    name: str
    description: str = ""
    parameters_schema: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("tool name must not be empty")

        if not isinstance(self.description, str):
            raise TypeError("description must be a string")

        if not isinstance(self.parameters_schema, Mapping):
            raise TypeError("parameters_schema must be a mapping")


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """Normalized request submitted to a model adapter."""

    model: str
    messages: Sequence[Message]

    generation: GenerationConfig = field(default_factory=GenerationConfig)
    reasoning: ReasoningConfig = field(default_factory=ReasoningConfig)
    tools: Sequence[ToolDefinition] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must not be empty")

        if isinstance(self.messages, (str, bytes)):
            raise TypeError("messages must be a sequence of Message instances")

        normalized_messages = tuple(self.messages)

        if isinstance(self.tools, (str, bytes)):
            raise TypeError("tools must be a sequence of ToolDefinition instances")

        normalized_tools = tuple(self.tools)

        if not normalized_messages:
            raise ValueError("messages must not be empty")

        if not all(isinstance(message, Message) for message in normalized_messages):
            raise TypeError("messages must contain Message instances")

        if not all(isinstance(tool, ToolDefinition) for tool in normalized_tools):
            raise TypeError("tools must contain ToolDefinition instances")

        if not isinstance(self.generation, GenerationConfig):
            raise TypeError("generation must be a GenerationConfig")

        if not isinstance(self.reasoning, ReasoningConfig):
            raise TypeError("reasoning must be a ReasoningConfig")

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
    metrics: ModelMetrics | None = None
    cost: CostBreakdown | None = None

    provider_metadata: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must not be empty")

        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must not be empty")

        normalized_tool_calls = tuple(self.tool_calls)

        if self.message is None and not normalized_tool_calls:
            raise ValueError("model response must contain a message or tool calls")

        if self.message is not None:
            if not isinstance(self.message, Message):
                raise TypeError("message must be a Message or None")

            if self.message.role != MessageRole.ASSISTANT:
                raise ValueError("model response message must have assistant role")

        if not all(isinstance(call, ToolCall) for call in normalized_tool_calls):
            raise TypeError("tool_calls must contain ToolCall instances")

        if not isinstance(self.finish_reason, FinishReason):
            raise TypeError("finish_reason must be a FinishReason")

        if self.usage is not None and not isinstance(self.usage, ModelUsage):
            raise TypeError("usage must be a ModelUsage instance")

        if self.metrics is not None and not isinstance(self.metrics, ModelMetrics):
            raise TypeError("metrics must be a ModelMetrics instance")

        if self.cost is not None and not isinstance(self.cost, CostBreakdown):
            raise TypeError("cost must be a CostBreakdown instance")

        if not isinstance(self.provider_metadata, Mapping):
            raise TypeError("provider_metadata must be a mapping")

        object.__setattr__(self, "tool_calls", normalized_tool_calls)
