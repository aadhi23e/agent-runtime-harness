```
 ===== MODEL LAYER =====
src/agent_runtime/models/metrics.py
src/agent_runtime/models/streaming.py
src/agent_runtime/models/protocols.py
src/agent_runtime/models/registry.py
src/agent_runtime/models/contracts.py
src/agent_runtime/models/adapters/ollama.py
src/agent_runtime/models/adapters/llama_cpp.py
src/agent_runtime/models/adapters/__init__.py
src/agent_runtime/models/capabilities.py
src/agent_runtime/models/errors.py
src/agent_runtime/models/__init__.py
"""Model Layer public API."""

from agent_runtime.models.adapters import LlamaCppAdapter, OllamaAdapter
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import (
    FinishReason,
    GenerationConfig,
    ModelRequest,
    ModelResponse,
    ModelUsage,
    ReasoningConfig,
    ToolCall,
    ToolDefinition,
)
from agent_runtime.models.errors import (
    ModelConnectionError,
    ModelError,
    ModelNotFoundError,
    ModelProviderAlreadyRegisteredError,
    ModelProviderNotFoundError,
    ModelRequestError,
    ModelResponseError,
    ModelTimeoutError,
)
from agent_runtime.models.metrics import ModelMetrics
from agent_runtime.models.protocols import ModelAdapter, StreamingModelAdapter
from agent_runtime.models.registry import ModelRegistry
from agent_runtime.models.streaming import ModelStreamEvent, StreamEventType

__all__ = [
    "FinishReason",
    "GenerationConfig",
    "ModelAdapter",
    "ModelCapabilities",
    "ModelConnectionError",
    "ModelError",
    "ModelNotFoundError",
    "ModelRequest",
    "ModelRequestError",
    "ModelResponse",
    "ModelResponseError",
    "ModelTimeoutError",
    "ModelUsage",
    "ToolCall",
    "ToolDefinition",
    "ModelProviderAlreadyRegisteredError",
    "ModelProviderNotFoundError",
    "ModelRegistry",
    "OllamaAdapter",
    "LlamaCppAdapter",
    "ModelStreamEvent",
    "StreamEventType",
    "StreamingModelAdapter",
    "ModelMetrics",
    "ReasoningConfig",
]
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
"""Registry for model provider adapters."""

from agent_runtime.models.errors import (
    ModelProviderAlreadyRegisteredError,
    ModelProviderNotFoundError,
)
from agent_runtime.models.protocols import ModelAdapter


class ModelRegistry:
    """Register and resolve model provider adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, ModelAdapter] = {}

    def register(
        self,
        adapter: ModelAdapter,
        *,
        replace: bool = False,
    ) -> None:
        """Register a model adapter."""

        provider = adapter.provider

        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("adapter provider must not be empty")

        provider = provider.strip().lower()

        if provider in self._adapters and not replace:
            raise ModelProviderAlreadyRegisteredError(
                f"Provider '{provider}' is already registered"
            )

        self._adapters[provider] = adapter

    def get(self, provider: str) -> ModelAdapter:
        """Retrieve a registered adapter by provider name."""

        normalized_provider = self._normalize_provider(provider)

        try:
            return self._adapters[normalized_provider]
        except KeyError as exc:
            raise ModelProviderNotFoundError(
                f"Provider '{normalized_provider}' is not registered"
            ) from exc

    def unregister(self, provider: str) -> ModelAdapter:
        """Remove and return a registered adapter."""

        normalized_provider = self._normalize_provider(provider)

        try:
            return self._adapters.pop(normalized_provider)
        except KeyError as exc:
            raise ModelProviderNotFoundError(
                f"Provider '{normalized_provider}' is not registered"
            ) from exc

    def has_provider(self, provider: str) -> bool:
        """Check whether a provider is registered."""

        normalized_provider = self._normalize_provider(provider)

        return normalized_provider in self._adapters

    def providers(self) -> tuple[str, ...]:
        """Return registered provider identifiers."""

        return tuple(self._adapters)

    @staticmethod
    def _normalize_provider(provider: str) -> str:
        """Normalize and validate a provider identifier."""

        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("provider must not be empty")

        return provider.strip().lower()
"""Provider-independent model adapter protocols."""

from collections.abc import AsyncIterator
from typing import Protocol

from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest, ModelResponse
from agent_runtime.models.streaming import ModelStreamEvent


class ModelAdapter(Protocol):
    """Interface that model provider adapters must implement."""

    @property
    def provider(self) -> str:
        """Return the provider identifier."""

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate a normalized model response."""

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        """Return capabilities for the specified model."""


class StreamingModelAdapter(ModelAdapter, Protocol):
    """Interface for model adapters that support streaming generation."""

    def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        """Stream normalized generation events."""
echo "===== TOOLS PUBLIC API ====="
cat src/agent_runtime/tools/__init__.py
===== CONTEXT PUBLIC API =====
"""Context management primitives for agent runtime."""

from agent_runtime.context.budget import ContextBudget
from agent_runtime.context.builder import BuiltContext, ContextBuilder
from agent_runtime.context.content import (
    ContentPart,
    FileContent,
    ImageContent,
    TextContent,
)
from agent_runtime.context.exceptions import (
    ContextBudgetExceededError,
    ContextError,
)
from agent_runtime.context.messages import Message, MessageRole
from agent_runtime.context.token_counter import (
    ApproximateTokenCounter,
    TokenCounter,
    TokenUsage,
)

__all__ = [
    "ApproximateTokenCounter",
    "BuiltContext",
    "ContentPart",
    "ContextBudget",
    "ContextBudgetExceededError",
    "ContextBuilder",
    "ContextError",
    "FileContent",
    "ImageContent",
    "Message",
    "MessageRole",
    "TextContent",
    "TokenCounter",
    "TokenUsage",
]
===== TOOLS PUBLIC API =====
"""Public API for the Tool Engine."""

from agent_runtime.tools.contracts import (
    RegisteredTool,
    ToolExecutionLimits,
    ToolExecutionResult,
)
from agent_runtime.tools.errors import (
    ToolAlreadyRegisteredError,
    ToolArgumentValidationError,
    ToolError,
    ToolExecutionError,
    ToolExecutionTimeoutError,
    ToolNotFoundError,
    ToolOutputLimitError,
    ToolOutputSerializationError,
    ToolRegistrationError,
    ToolSchemaError,
)
from agent_runtime.tools.executor import ToolExecutor
from agent_runtime.tools.registry import ToolRegistry
from agent_runtime.tools.schema import ToolArgumentValidator

__all__ = [
    "RegisteredTool",
    "ToolAlreadyRegisteredError",
    "ToolArgumentValidationError",
    "ToolArgumentValidator",
    "ToolError",
    "ToolExecutionError",
    "ToolExecutionLimits",
    "ToolExecutionResult",
    "ToolExecutionTimeoutError",
    "ToolExecutor",
    "ToolNotFoundError",
    "ToolOutputLimitError",
    "ToolOutputSerializationError",
    "ToolRegistrationError",
    "ToolRegistry",
    "ToolSchemaError",
]
===== RUNTIME PUBLIC API AND EXECUTOR =====
"""Agent runtime public API."""

from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.errors import (
    AgentConfigurationError,
    AgentExecutionError,
    AgentMemoryPersistenceError,
    AgentModelExecutionError,
    AgentRuntimeError,
    AgentSessionNotFoundError,
    AgentStepLimitExceededError,
    AgentToolCallLimitExceededError,
    AgentToolExecutionError,
)
from agent_runtime.runtime.executor import AgentExecutor

__all__ = [
    "AgentConfigurationError",
    "AgentExecutionError",
    "AgentExecutor",
    "AgentModelExecutionError",
    "AgentRunConfig",
    "AgentRuntimeError",
    "AgentStepLimitExceededError",
    "AgentToolCallLimitExceededError",
    "AgentToolExecutionError",
    "AgentMemoryPersistenceError",
    "AgentSessionNotFoundError",
]
"""Configuration for agent execution."""

from dataclasses import dataclass, field

from agent_runtime.models.contracts import GenerationConfig, ReasoningConfig
from agent_runtime.runtime.errors import AgentConfigurationError


@dataclass(frozen=True, slots=True)
class AgentRunConfig:
    """Configuration shared across a single agent run."""

    model: str
    provider: str | None = None
    max_steps: int = 8
    max_tool_calls: int = 16

    generation: GenerationConfig = field(default_factory=GenerationConfig)
    reasoning: ReasoningConfig = field(default_factory=ReasoningConfig)

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise AgentConfigurationError("model must not be empty")

        object.__setattr__(self, "model", self.model.strip())

        if self.provider is not None:
            if not isinstance(self.provider, str) or not self.provider.strip():
                raise AgentConfigurationError("provider must not be empty")

            object.__setattr__(self, "provider", self.provider.strip().lower())

        if not isinstance(self.max_steps, int) or isinstance(self.max_steps, bool):
            raise TypeError("max_steps must be an integer")

        if self.max_steps <= 0:
            raise AgentConfigurationError("max_steps must be positive")

        if not isinstance(self.max_tool_calls, int) or isinstance(
            self.max_tool_calls, bool
        ):
            raise TypeError("max_tool_calls must be an integer")

        if self.max_tool_calls < 0:
            raise AgentConfigurationError("max_tool_calls cannot be negative")

        if not isinstance(self.generation, GenerationConfig):
            raise TypeError("generation must be a GenerationConfig")

        if not isinstance(self.reasoning, ReasoningConfig):
            raise TypeError("reasoning must be a ReasoningConfig")
  """Agent execution, tool orchestration, and optional session persistence."""

import json
from collections.abc import Sequence
from typing import cast

from agent_runtime.context import (
    ContextBudget,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.memory.protocols import SessionStore
from agent_runtime.models import ModelRegistry
from agent_runtime.models.contracts import (
    JSONValue,
    ModelRequest,
    ModelResponse,
)
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.errors import (
    AgentConfigurationError,
    AgentExecutionError,
    AgentMemoryPersistenceError,
    AgentModelExecutionError,
    AgentSessionNotFoundError,
    AgentStepLimitExceededError,
    AgentToolCallLimitExceededError,
    AgentToolExecutionError,
)
from agent_runtime.tools import (
    ToolExecutionResult,
    ToolExecutor,
    ToolRegistry,
)


class AgentExecutor:
    """Coordinate model generation, tools, and optional session persistence."""

    def __init__(
        self,
        model_registry: ModelRegistry,
        context_builder: ContextBuilder,
        tool_registry: ToolRegistry | None = None,
        tool_executor: ToolExecutor | None = None,
        *,
        session_store: SessionStore | None = None,
    ) -> None:
        if (tool_registry is None) != (tool_executor is None):
            raise ValueError(
                "tool_registry and tool_executor must be provided together"
            )

        self._model_registry = model_registry
        self._context_builder = context_builder
        self._tool_registry = tool_registry
        self._tool_executor = tool_executor
        self._session_store = session_store

    async def execute(
        self,
        config: AgentRunConfig,
        messages: Sequence[Message],
        *,
        system_instructions: str | None = None,
        developer_instructions: str | None = None,
        budget: ContextBudget | None = None,
        session_id: str | None = None,
    ) -> ModelResponse:
        """Run a bounded model/tool orchestration loop.

        When session_id is provided, messages are treated as new messages
        for that session. Existing session history is loaded automatically.
        """

        self._validate_execution_inputs(config, messages)

        if session_id is not None:
            if not isinstance(session_id, str) or not session_id.strip():
                raise AgentConfigurationError("session_id must be a non-empty string")
            session_id = session_id.strip()

            if self._session_store is None:
                raise AgentConfigurationError(
                    "A SessionStore must be configured to execute with session_id"
                )

        if config.provider is None:
            raise AgentConfigurationError(
                "provider must be specified in AgentRunConfig"
            )

        try:
            adapter = self._model_registry.get(config.provider)
        except Exception as exc:
            raise AgentConfigurationError(
                f"No model adapter is registered for provider '{config.provider}'"
            ) from exc

        if session_id is None:
            conversation = list(messages)
        else:
            conversation = await self._load_session_messages(session_id)

            for message in messages:
                await self._persist_session_message(session_id, message)
                conversation.append(message)

        tool_calls_executed = 0

        for step in range(1, config.max_steps + 1):
            try:
                built_context = self._context_builder.build(
                    conversation,
                    system_instructions=system_instructions,
                    developer_instructions=developer_instructions,
                    budget=budget,
                )
            except Exception as exc:
                raise AgentExecutionError("Failed to build the model context") from exc

            definitions = (
                self._tool_registry.get_definitions()
                if self._tool_registry is not None
                else ()
            )

            request = ModelRequest(
                model=config.model,
                messages=built_context.messages,
                generation=config.generation,
                reasoning=config.reasoning,
                tools=definitions,
            )

            try:
                response = await adapter.generate(request)
            except Exception as exc:
                raise AgentModelExecutionError(
                    f"Model generation failed for provider '{config.provider}' "
                    f"and model '{config.model}'"
                ) from exc

            if not isinstance(response, ModelResponse):
                raise AgentModelExecutionError(
                    "Model adapter returned an invalid response; expected ModelResponse"
                )

            if response.tool_calls:
                if self._tool_registry is None or self._tool_executor is None:
                    raise AgentExecutionError(
                        "The model returned tool calls, but no Tool Engine "
                        "was configured"
                    )

                requested_calls = len(response.tool_calls)
                remaining_calls = config.max_tool_calls - tool_calls_executed

                if requested_calls > remaining_calls:
                    raise AgentToolCallLimitExceededError(
                        f"Agent tool-call limit of {config.max_tool_calls} "
                        f"would be exceeded: {tool_calls_executed} already "
                        f"executed, {requested_calls} requested"
                    )

                assistant_tool_message = self._build_assistant_tool_message(response)
                await self._persist_and_append(
                    conversation,
                    assistant_tool_message,
                    session_id,
                )

             for tool_call in response.tool_calls:
                    try:
                        result = await self._tool_executor.execute(tool_call)
                    except Exception as exc:
                        raise AgentToolExecutionError(
                            f"Tool engine failed while executing '{tool_call.name}'"
                        ) from exc

                    if not isinstance(result, ToolExecutionResult):
                        raise AgentToolExecutionError(
                            "Tool executor returned an invalid result; "
                            "expected ToolExecutionResult"
                        )

                    tool_result_message = self._build_tool_result_message(result)
                    await self._persist_and_append(
                        conversation,
                        tool_result_message,
                        session_id,
                    )
                    tool_calls_executed += 1

                if step == config.max_steps:
                    raise AgentStepLimitExceededError(
                        f"Agent reached its maximum of {config.max_steps} "
                        "model steps while tool calls were still pending"
                    )

                continue

            if response.message is not None:
                await self._persist_and_append(
                    conversation,
                    response.message,
                    session_id,
                )

            return response

        raise AgentStepLimitExceededError(
            f"Agent exceeded its maximum of {config.max_steps} model steps"
        )

    async def _load_session_messages(
        self,
        session_id: str,
    ) -> list[Message]:
        """Load the existing conversation history for a session."""

        if self._session_store is None:
            raise AgentConfigurationError("No SessionStore is configured")

        try:
            session = await self._session_store.get_session(session_id)
            if session is None:
                raise AgentSessionNotFoundError(
                    f"Session {session_id!r} does not exist"
                )

            return list(await self._session_store.list_messages(session_id))
        except AgentSessionNotFoundError:
            raise
        except Exception as exc:
            raise AgentMemoryPersistenceError(
                f"Could not load session {session_id!r}"
            ) from exc

    async def _persist_session_message(
        self,
        session_id: str,
        message: Message,
    ) -> None:
        """Persist one message to the active session."""

        if self._session_store is None:
            raise AgentConfigurationError("No SessionStore is configured")

        try:
            await self._session_store.append_message(session_id, message)
        except Exception as exc:
            raise AgentMemoryPersistenceError(
                f"Could not persist a message for session {session_id!r}"
            ) from exc

    async def _persist_and_append(
        self,
        conversation: list[Message],
        message: Message,
        session_id: str | None,
    ) -> None:
        """Persist a message when session-backed, then update local history."""

        if session_id is not None:
            await self._persist_session_message(session_id, message)

        conversation.append(message)

    @staticmethod
    def _validate_execution_inputs(
        config: AgentRunConfig,
        messages: Sequence[Message],
    ) -> None:
        """Validate inputs before starting an agent run."""

        if not isinstance(config, AgentRunConfig):
            raise TypeError("config must be an AgentRunConfig")

        if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence):
            raise TypeError("messages must be a sequence of Message objects")

        if not messages:
            raise AgentExecutionError("At least one conversation message is required")

        if not all(isinstance(message, Message) for message in messages):
            raise TypeError("messages must contain only Message objects")

    @staticmethod
    def _build_assistant_tool_message(
        response: ModelResponse,
    ) -> Message:
        """Preserve the assistant's structured tool-call history."""

        tool_calls = tuple(
            {
                "id": call.id,
                "name": call.name,
                "arguments": dict(call.arguments),
            }
            for call in response.tool_calls
        )

        content = response.message.content if response.message is not None else ()

        return Message(
            role=MessageRole.ASSISTANT,
            content=content,
            tool_calls=tool_calls,
        )

    @staticmethod
    def _build_tool_result_message(
        result: ToolExecutionResult,
    ) -> Message:
        """Convert a tool execution result into a model-readable message."""

        if result.success:
            content_data: JSONValue = cast(JSONValue, result.result)
        else:
            content_data = {
                "error": {
                    "type": result.error_type,
                    "message": result.error_message,
                }
            }

        content = json.dumps(
            content_data,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

        return Message(
            role=MessageRole.TOOL,
            content=content,
            name=result.tool_name,
            tool_call_id=result.call_id,
        )
===== MEMORY PUBLIC API AND SQLITE STORE =====
"""Public API for the Memory component."""

from agent_runtime.memory.errors import (
    MemoryError,
    MemoryNotFoundError,
    MemoryPersistenceError,
    MemoryRecordError,
    MemorySerializationError,
    SessionNotFoundError,
)
from agent_runtime.memory.protocols import MemoryStore, SessionStore
from agent_runtime.memory.records import MemoryQuery, MemoryRecord, SessionRecord
from agent_runtime.memory.sqlite import SQLiteMemoryStore

__all__ = [
    "MemoryError",
    "MemoryNotFoundError",
    "MemoryPersistenceError",
    "MemoryQuery",
    "MemoryRecord",
    "MemoryRecordError",
    "MemorySerializationError",
    "MemoryStore",
    "SessionNotFoundError",
    "SessionRecord",
    "SessionStore",
    "SQLiteMemoryStore",
]
"""Data records and query contracts for persistent memory."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime


def _utc_now() -> datetime:
    """Return the current UTC timestamp."""

    return datetime.now(UTC)


def _validate_timestamp(name: str, value: datetime) -> None:
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime")

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def _normalize_metadata(value: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("metadata must be a mapping")

    if not all(isinstance(key, str) and key.strip() for key in value):
        raise ValueError("metadata keys must be non-empty strings")

    return dict(value)


@dataclass(frozen=True, slots=True)
class SessionRecord:
    """Persistent metadata describing a conversation session."""

    id: str
    user_id: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("session id must not be empty")

        if self.user_id is not None:
            if not isinstance(self.user_id, str) or not self.user_id.strip():
                raise ValueError("user_id must be a non-empty string or None")

        _validate_timestamp("created_at", self.created_at)
        _validate_timestamp("updated_at", self.updated_at)

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        object.__setattr__(self, "metadata", _normalize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    """A persistent piece of information associated with an optional user or session."""

    id: str
    content: str
    user_id: str | None = None
    session_id: str | None = None
    tags: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("memory id must not be empty")

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("memory content must not be empty")

        for name, value in (
            ("user_id", self.user_id),
            ("session_id", self.session_id),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")

        if isinstance(self.tags, str):
            raise TypeError("tags must be a sequence of strings, not a string")

        normalized_tags = tuple(self.tags)

        if not all(isinstance(tag, str) and tag.strip() for tag in normalized_tags):
            raise ValueError("tags must contain non-empty strings")

        _validate_timestamp("created_at", self.created_at)
        _validate_timestamp("updated_at", self.updated_at)

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        object.__setattr__(self, "tags", normalized_tags)
        object.__setattr__(self, "metadata", _normalize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class MemoryQuery:
    """Explicit filters for retrieving stored memory records.

    Search is initially metadata/content-store driven. Semantic similarity
    search can be introduced by a future retrieval implementation.
    """

    user_id: str | None = None
    session_id: str | None = None
    tags: tuple[str, ...] = ()
    limit: int = 20

    def __post_init__(self) -> None:
        for name, value in (
            ("user_id", self.user_id),
            ("session_id", self.session_id),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")

        if isinstance(self.tags, str):
            raise TypeError("tags must be a sequence of strings, not a string")

        normalized_tags = tuple(self.tags)

        if not all(isinstance(tag, str) and tag.strip() for tag in normalized_tags):
            raise ValueError("tags must contain non-empty strings")

        if not isinstance(self.limit, int) or isinstance(self.limit, bool):
            raise TypeError("limit must be an integer")

        if self.limit <= 0:
            raise ValueError("limit must be positive")

        object.__setattr__(self, "tags", normalized_tags)
"""SQLite persistence backend for sessions and long-term memory."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_runtime.context import (
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.context.content import ContentPart
from agent_runtime.memory.errors import (
    MemoryPersistenceError,
    MemorySerializationError,
    SessionNotFoundError,
)
from agent_runtime.memory.records import (
    MemoryQuery,
    MemoryRecord,
    SessionRecord,
)


class SQLiteMemoryStore:
    """SQLite implementation of SessionStore and MemoryStore.

    Each operation uses its own SQLite connection. The database must be
    initialized explicitly before other operations are performed.

    This implementation uses file-backed databases. Use a temporary
    directory or file for tests rather than an in-memory database.
    """

    def __init__(self, path: str | Path) -> None:
        if str(path) == ":memory:":
            raise ValueError("SQLiteMemoryStore requires a file-backed database.")

        self._path = Path(path)
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    async def initialize(self) -> None:
        """Create the database and its tables if they do not exist."""

        await asyncio.to_thread(self._initialize)

    def _initialize(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)

            with self._connect() as connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        user_id TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        metadata TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        name TEXT,
                        tool_call_id TEXT,
                        tool_calls TEXT NOT NULL,
                        FOREIGN KEY(session_id)
                            REFERENCES sessions(id)
                            ON DELETE CASCADE
                    );

                    CREATE INDEX IF NOT EXISTS idx_messages_session
                    ON messages(session_id, id);

                    CREATE TABLE IF NOT EXISTS memories (
                        id TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        user_id TEXT,
                        session_id TEXT,
                        tags TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        metadata TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_memories_user
                    ON memories(user_id);

                    CREATE INDEX IF NOT EXISTS idx_memories_session
                    ON memories(session_id);
                    """
                )

            self._initialized = True

        except sqlite3.Error as exc:
            raise MemoryPersistenceError(
                "Could not initialize the SQLite database."
            ) from exc

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            raise MemoryPersistenceError(
                "SQLiteMemoryStore must be initialized before use. "
                "Call await store.initialize()."
            )

    @staticmethod
    def _serialize(value: object) -> str:
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError(
                "Value cannot be serialized as JSON."
            ) from exc

    @staticmethod
    def _deserialize(value: str) -> Any:
        try:
            return json.loads(value)
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError("Stored JSON data is invalid.") from exc

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return value.isoformat()

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        try:
            timestamp = datetime.fromisoformat(value)
        except ValueError as exc:
            raise MemorySerializationError("Stored timestamp is invalid.") from exc

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise MemorySerializationError("Stored timestamp must be timezone-aware.")

        return timestamp

    @classmethod
    def _serialize_content(cls, message: Message) -> str:
        parts: list[dict[str, object]] = []

        for part in message.content:
            if isinstance(part, TextContent):
                parts.append(
                    {
                        "type": "text",
                        "text": part.text,
                        "source": part.source,
                    }
                )
            elif isinstance(part, ImageContent):
                parts.append(
                    {
                        "type": "image",
                        "uri": part.uri,
                        "detail": part.detail,
                    }
                )
            elif isinstance(part, FileContent):
                parts.append(
                    {
                        "type": "file",
                        "uri": part.uri,
                        "mime_type": part.mime_type,
                        "filename": part.filename,
                    }
                )
            else:
                raise MemorySerializationError(
                    "Message contains an unsupported content type."
                )

        return cls._serialize(parts)

    @classmethod
    def _deserialize_content(cls, value: str) -> tuple[ContentPart, ...]:
        raw_parts = cls._deserialize(value)

        if not isinstance(raw_parts, list):
            raise MemorySerializationError("Stored message content must be a list.")

        parts = []

        try:
            for part in raw_parts:
                if not isinstance(part, dict):
                    raise MemorySerializationError(
                        "Stored content part must be an object."
                    )

                content_type = part.get("type")

                if content_type == "text":
                    parts.append(
                        TextContent(
                            text=part["text"],
                            source=part.get("source"),
                        )
                    )
                elif content_type == "image":
                    parts.append(
                        ImageContent(
                            uri=part["uri"],
                            detail=part.get("detail", "auto"),
                        )
                    )
                elif content_type == "file":
                    parts.append(
                        FileContent(
                            uri=part["uri"],
                            mime_type=part["mime_type"],
                            filename=part.get("filename"),
                        )
                    )
                else:
                    raise MemorySerializationError(
                        f"Unsupported stored content type: {content_type!r}."
                    )

        except (KeyError, TypeError, ValueError) as exc:
            if isinstance(exc, MemorySerializationError):
                raise

            raise MemorySerializationError(
                "Stored message content is invalid."
            ) from exc

        return tuple(parts)

    @classmethod
    def _message_to_row(cls, message: Message) -> tuple:
        return (
            message.role.value,
            cls._serialize_content(message),
            message.name,
            message.tool_call_id,
            cls._serialize(message.tool_calls),
        )

    @classmethod
    def _message_from_row(cls, row: sqlite3.Row) -> Message:
        tool_calls = cls._deserialize(row["tool_calls"])

        if not isinstance(tool_calls, list):
            raise MemorySerializationError("Stored tool calls must be a list.")

        try:
            return Message(
                role=MessageRole(row["role"]),
                content=cls._deserialize_content(row["content"]),
                name=row["name"],
                tool_call_id=row["tool_call_id"],
                tool_calls=tuple(tool_calls),
            )
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError(
                "Stored message could not be reconstructed."
            ) from exc

    @classmethod
    def _session_from_row(cls, row: sqlite3.Row) -> SessionRecord:
        return SessionRecord(
            id=row["id"],
            user_id=row["user_id"],
            created_at=cls._parse_timestamp(row["created_at"]),
            updated_at=cls._parse_timestamp(row["updated_at"]),
            metadata=cls._deserialize(row["metadata"]),
        )

    @classmethod
    def _memory_from_row(cls, row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=row["id"],
            content=row["content"],
            user_id=row["user_id"],
            session_id=row["session_id"],
            tags=tuple(cls._deserialize(row["tags"])),
            created_at=cls._parse_timestamp(row["created_at"]),
            updated_at=cls._parse_timestamp(row["updated_at"]),
            metadata=cls._deserialize(row["metadata"]),
        )

    # Session operations

    async def create(self, session: SessionRecord) -> SessionRecord:
        return await asyncio.to_thread(self._create_session, session)

    def _create_session(self, session: SessionRecord) -> SessionRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO sessions (
                        id, user_id, created_at, updated_at, metadata
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        session.id,
                        session.user_id,
                        self._timestamp(session.created_at),
                        self._timestamp(session.updated_at),
                        self._serialize(session.metadata),
                    ),
                )
            return session
        except sqlite3.IntegrityError as exc:
            raise MemoryPersistenceError(
                f"Session {session.id!r} already exists or is invalid."
            ) from exc
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not create session.") from exc

    async def get_session(self, session_id: str) -> SessionRecord | None:
        return await asyncio.to_thread(self._get_session, session_id)

    def _get_session(self, session_id: str) -> SessionRecord | None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT * FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

            return self._session_from_row(row) if row else None
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not retrieve session.") from exc

    async def update(self, session: SessionRecord) -> SessionRecord:
        return await asyncio.to_thread(self._update_session, session)

    def _update_session(self, session: SessionRecord) -> SessionRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    UPDATE sessions
                    SET user_id = ?, updated_at = ?, metadata = ?
                    WHERE id = ?
                    """,
                    (
                        session.user_id,
                        self._timestamp(session.updated_at),
                        self._serialize(session.metadata),
                        session.id,
                    ),
                )

                if cursor.rowcount == 0:
                    raise SessionNotFoundError(
                        f"Session {session.id!r} does not exist."
                    )

            return session
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not update session.") from exc

    async def delete_session(self, session_id: str) -> bool:
        return await asyncio.to_thread(self._delete_session, session_id)

    def _delete_session(self, session_id: str) -> bool:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "DELETE FROM sessions WHERE id = ?",
                    (session_id,),
                )
            return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not delete session.") from exc

    async def append_message(
        self,
        session_id: str,
        message: Message,
    ) -> None:
        await asyncio.to_thread(
            self._append_message,
            session_id,
            message,
        )

    def _append_message(self, session_id: str, message: Message) -> None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                exists = connection.execute(
                    "SELECT 1 FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

                if exists is None:
                    raise SessionNotFoundError(
                        f"Session {session_id!r} does not exist."
                    )

                connection.execute(
                    """
                    INSERT INTO messages (
                        session_id, role, content, name,
                        tool_call_id, tool_calls
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, *self._message_to_row(message)),
                )

                connection.execute(
                    """
                    UPDATE sessions
                    SET updated_at = ?
                    WHERE id = ?
                    """,
                    (self._timestamp(datetime.now(UTC)), session_id),
                )

        except SessionNotFoundError, MemorySerializationError:
            raise
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not append session message.") from exc

    async def list_messages(self, session_id: str) -> tuple[Message, ...]:
        return await asyncio.to_thread(self._list_messages, session_id)

    def _list_messages(self, session_id: str) -> tuple[Message, ...]:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                exists = connection.execute(
                    "SELECT 1 FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

                if exists is None:
                    raise SessionNotFoundError(
                        f"Session {session_id!r} does not exist."
                    )

                rows = connection.execute(
                    """
                    SELECT * FROM messages
                    WHERE session_id = ?
                    ORDER BY id ASC
                    """,
                    (session_id,),
                ).fetchall()

            return tuple(self._message_from_row(row) for row in rows)
        except sqlite3.Error as exc:
            raise MemoryPersistenceError(
                "Could not retrieve session messages."
            ) from exc

    # Long-term memory operations

    async def save(self, memory: MemoryRecord) -> MemoryRecord:
        return await asyncio.to_thread(self._save_memory, memory)

    def _save_memory(self, memory: MemoryRecord) -> MemoryRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO memories (
                        id, content, user_id, session_id, tags,
                        created_at, updated_at, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        content = excluded.content,
                        user_id = excluded.user_id,
                        session_id = excluded.session_id,
                        tags = excluded.tags,
                        updated_at = excluded.updated_at,
                        metadata = excluded.metadata
                    """,
                    (
                        memory.id,
                        memory.content,
                        memory.user_id,
                        memory.session_id,
                        self._serialize(memory.tags),
                        self._timestamp(memory.created_at),
                        self._timestamp(memory.updated_at),
                        self._serialize(memory.metadata),
                    ),
                )

            return memory
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not save memory.") from exc

    async def get_memory(self, memory_id: str) -> MemoryRecord | None:
        return await asyncio.to_thread(self._get_memory, memory_id)

    def _get_memory(self, memory_id: str) -> MemoryRecord | None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT * FROM memories WHERE id = ?",
                    (memory_id,),
                ).fetchone()

            return self._memory_from_row(row) if row else None
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not retrieve memory.") from exc

    async def search(self, query: MemoryQuery) -> tuple[MemoryRecord, ...]:
        return await asyncio.to_thread(self._search_memories, query)

    def _search_memories(
        self,
        query: MemoryQuery,
    ) -> tuple[MemoryRecord, ...]:
        self._ensure_initialized()

        conditions = []
        parameters: list[object] = []

        if query.user_id is not None:
            conditions.append("user_id = ?")
            parameters.append(query.user_id)

        if query.session_id is not None:
            conditions.append("session_id = ?")
            parameters.append(query.session_id)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        try:
            with self._connect() as connection:
                rows = connection.execute(
                    f"""
                    SELECT * FROM memories
                    {where}
                    ORDER BY updated_at DESC, id ASC
                    """,
                    parameters,
                ).fetchall()

            records = tuple(self._memory_from_row(row) for row in rows)

            if query.tags:
                requested_tags = set(query.tags)
                records = tuple(
                    record
                    for record in records
                    if requested_tags.issubset(set(record.tags))
                )

            return records[: query.limit]

        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not search memories.") from exc

    async def delete_memory(self, memory_id: str) -> bool:
        """Delete a memory record by ID."""

        return await asyncio.to_thread(self._delete_memory, memory_id)

    def _delete_memory(self, memory_id: str) -> bool:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "DELETE FROM memories WHERE id = ?",
                    (memory_id,),
                )
            return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not delete memory.") from exc
===== PROJECT CONFIGURATION =====

[project]
name = "agent-runtime-harness"
version = "0.6.0"
description = "A modular Python SDK for building, orchestrating, and observing AI agents."
readme = "README.md"
requires-python = ">=3.14"
license = "MIT"
authors = [
    { name = "aadhi" },
]
keywords = [
    "ai",
    "agents",
    "agent-runtime",
    "agent-sdk",
    "llm",
    "tool-calling",
    "python",
]
classifiers = [
    "Development Status :: 2 - Pre-Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.14",
    "Topic :: Scientific/Engineering :: Artificial Intelligence",
]

dependencies = [
    "httpx>=0.28,<1.0",
    "jsonschema>=4.23,<5",
]

[dependency-groups]
dev = [
    "pytest>=9.0",
    "pytest-asyncio>=1.5.0",
    "ruff>=0.14",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/agent_runtime"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-ra"

[tool.ruff]
line-length = 88
target-version = "py314"

[tool.ruff.lint]
select = [
    "E",
    "F",
    "I",
    "UP",
    "B",
]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
src/agent_runtime/memory/__init__.py
src/agent_runtime/tools/__init__.py
src/agent_runtime/context/__init__.py
src/agent_runtime/runtime/__init__.py
src/agent_runtime/__init__.py
src/agent_runtime/models/adapters/__init__.py
src/agent_runtime/models/__init__.py
"""Ollama model provider adapter."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from time import perf_counter
from typing import cast
from uuid import uuid4

import httpx

from agent_runtime.context import Message, MessageRole, TextContent
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import (
    FinishReason,
    JSONValue,
    ModelRequest,
    ModelResponse,
    ModelUsage,
    ToolCall,
)
from agent_runtime.models.errors import (
    ModelConnectionError,
    ModelError,
    ModelNotFoundError,
    ModelRequestError,
    ModelResponseError,
    ModelTimeoutError,
)
from agent_runtime.models.metrics import ModelMetrics
from agent_runtime.models.streaming import (
    ModelStreamEvent,
    StreamEventType,
)


class OllamaAdapter:
    """Communicate with models through the Ollama HTTP API."""

    provider = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must not be empty")

        if timeout <= 0:
            raise ValueError("timeout must be positive")

        self._client = http_client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )
        self._owns_client = http_client is None

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate a non-streaming response through Ollama."""

        payload = self._build_chat_payload(request)

        try:
            response = await self._client.post("/api/chat", json=payload)
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("Ollama request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"Ollama HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError("Ollama returned invalid JSON") from exc

        return self._parse_chat_response(data, request.model)

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        """Retrieve model capabilities from Ollama."""

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must not be empty")

        try:
            response = await self._client.post(
                "/api/show",
                json={"model": model},
            )
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError(
                "Ollama model information request timed out"
            ) from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"Ollama HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError(
                "Ollama returned invalid model information"
            ) from exc

        if not isinstance(data, dict):
            raise ModelResponseError("Ollama model information must be a JSON object")

        raw_capabilities = data.get("capabilities", [])

        if not isinstance(raw_capabilities, list):
            raise ModelResponseError("Ollama model capabilities must be a list")

        capabilities = {item for item in raw_capabilities if isinstance(item, str)}

        supports_reasoning = "thinking" in capabilities

        return ModelCapabilities(
            supports_streaming=True,
            supports_tool_calling="tools" in capabilities,
            supports_vision="vision" in capabilities,
            # JSON mode is not currently mapped by this adapter's request builder.
            supports_json_mode=False,
            supports_reasoning=supports_reasoning,
            supports_reasoning_effort=supports_reasoning,
            supports_reasoning_summaries=False,
            supports_reasoning_events=supports_reasoning,
            context_window_tokens=self._extract_context_window(data),
        )

    async def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        """Stream normalized generation events through Ollama."""

        payload = self._build_chat_payload(request)
        payload["stream"] = True

        tool_calls_by_index: dict[int, dict[str, object]] = {}

        usage: ModelUsage | None = None
        metrics: ModelMetrics | None = None
        done_reason: object = None

        has_tool_calls = False
        received_terminal_chunk = False
        reasoning_active = False

        started_at = perf_counter()
        first_text_at: float | None = None

        try:
            async with self._client.stream(
                "POST",
                "/api/chat",
                json=payload,
            ) as response:
                self._raise_for_status(response)

                yield ModelStreamEvent(
                    type=StreamEventType.MESSAGE_START,
                )

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue

                    try:
                        data = json.loads(line)

                    except json.JSONDecodeError as exc:
                        raise ModelResponseError(
                            "Ollama returned invalid streaming JSON"
                        ) from exc

                    if not isinstance(data, dict):
                        raise ModelResponseError(
                            "Ollama stream chunk must be a JSON object"
                        )

                    raw_message = data.get("message", {})

                    if not isinstance(raw_message, dict):
                        raise ModelResponseError(
                            "Ollama stream message must be a JSON object"
                        )

                    # Ollama's `thinking` field is private reasoning content.
                    # Use its presence only to signal the phase; never expose it.
                    raw_thinking = raw_message.get("thinking")

                    if isinstance(raw_thinking, str) and raw_thinking:
                        if not reasoning_active:
                            reasoning_active = True
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_STARTED,
                            )

                    content = raw_message.get("content", "")

                    if not isinstance(content, str):
                        raise ModelResponseError(
                            "Ollama stream content must be a string"
                        )

                    if content:
                        if reasoning_active:
                            reasoning_active = False
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_ENDED,
                            )

                        if first_text_at is None:
                            first_text_at = perf_counter()

                        yield ModelStreamEvent(
                            type=StreamEventType.TEXT_DELTA,
                            text=content,
                        )

                    # Only an explicitly designated provider summary is public.
                    # Raw `thinking` is deliberately never mapped to this event.
                    reasoning_summary = raw_message.get("reasoning_summary")

                    if isinstance(reasoning_summary, str) and reasoning_summary:
                        yield ModelStreamEvent(
                            type=StreamEventType.REASONING_SUMMARY_DELTA,
                            reasoning_summary=reasoning_summary,
                        )

                    raw_tool_calls = raw_message.get("tool_calls", [])

                    if not isinstance(raw_tool_calls, list):
                        raise ModelResponseError(
                            "Ollama stream tool_calls must be a list"
                        )

                    for index, raw_call in enumerate(raw_tool_calls):
                        if not isinstance(raw_call, dict):
                            raise ModelResponseError(
                                "Ollama stream tool call must be an object"
                            )

                        function = raw_call.get("function")

                        if not isinstance(function, dict):
                            raise ModelResponseError(
                                "Ollama stream tool call is missing its function"
                            )

                        accumulated = tool_calls_by_index.setdefault(
                            index,
                            {
                                "id": f"ollama_{uuid4().hex}",
                                "name": "",
                                "arguments": {},
                            },
                        )

                        name = function.get("name")
                        arguments = function.get("arguments", {})

                        delta_name: str | None = None
                        delta_arguments: str | None = None

                        if isinstance(name, str) and name:
                            accumulated["name"] = name
                            delta_name = name

                        if isinstance(arguments, Mapping):
                            current_arguments = accumulated["arguments"]

                            if not isinstance(current_arguments, dict):
                                raise ModelResponseError(
                                    "Invalid accumulated Ollama tool arguments"
                                )

                            current_arguments.update(arguments)
                            delta_arguments = json.dumps(dict(arguments))

                        elif isinstance(arguments, str) and arguments:
                            current_arguments = accumulated["arguments"]

                            if not isinstance(current_arguments, str):
                                current_arguments = ""

                            accumulated["arguments"] = current_arguments + arguments
                            delta_arguments = arguments

                        elif arguments not in ({}, None):
                            raise ModelResponseError(
                                "Ollama tool arguments must be an object or JSON string"
                            )

                        has_tool_calls = True

                        if delta_name is not None or delta_arguments is not None:
                            call_id = accumulated["id"]

                            yield ModelStreamEvent(
                                type=StreamEventType.TOOL_CALL_DELTA,
                                tool_call_index=index,
                                tool_call_id=(
                                    call_id if isinstance(call_id, str) else None
                                ),
                                tool_name=delta_name,
                                tool_arguments_delta=delta_arguments,
                            )

                    if data.get("done") is True:
                        received_terminal_chunk = True

                        if reasoning_active:
                            reasoning_active = False
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_ENDED,
                            )

                        usage = self._parse_usage(data)
                        done_reason = data.get("done_reason")

                        time_to_first_token = (
                            first_text_at - started_at
                            if first_text_at is not None
                            else None
                        )

                        metrics = self._parse_metrics(
                            data,
                            time_to_first_token=time_to_first_token,
                        )

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("Ollama streaming request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(
                f"Ollama streaming HTTP request failed: {exc}"
            ) from exc

        if not received_terminal_chunk:
            raise ModelResponseError("Ollama stream ended without a terminal chunk")

        for index, accumulated in tool_calls_by_index.items():
            name = accumulated["name"]
            arguments = accumulated["arguments"]
            call_id = accumulated["id"]

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    f"Ollama stream tool call {index} has no valid name"
                )

            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)

                except json.JSONDecodeError as exc:
                    raise ModelResponseError(
                        "Ollama stream tool arguments contain invalid JSON"
                    ) from exc

            if not isinstance(arguments, Mapping):
                raise ModelResponseError(
                    "Ollama stream tool arguments must be a JSON object"
                )

            tool_call = ToolCall(
                id=(
                    call_id
                    if isinstance(call_id, str) and call_id.strip()
                    else f"ollama_{uuid4().hex}"
                ),
                name=name,
                arguments=cast(
                    Mapping[str, JSONValue],
                    dict(arguments),
                ),
            )

            yield ModelStreamEvent(
                type=StreamEventType.TOOL_CALL_COMPLETE,
                tool_call=tool_call,
            )

        if usage is not None:
            yield ModelStreamEvent(
                type=StreamEventType.USAGE,
                usage=usage,
            )

        if metrics is not None:
            yield ModelStreamEvent(
                type=StreamEventType.METRICS,
                metrics=metrics,
            )

        yield ModelStreamEvent(
            type=StreamEventType.MESSAGE_END,
            finish_reason=self._parse_finish_reason(
                done_reason,
                has_tool_calls=has_tool_calls,
            ),
        )

    async def aclose(self) -> None:
        """Close the internally managed HTTP client."""

        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> OllamaAdapter:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    @staticmethod
    def _build_chat_payload(
        request: ModelRequest,
    ) -> dict[str, object]:
        """Convert a normalized request into Ollama's chat format."""

        messages: list[dict[str, object]] = []

        for message in request.messages:
            role = message.role.value

            if message.role == MessageRole.DEVELOPER:
                role = "system"

            if not all(isinstance(part, TextContent) for part in message.content):
                raise ModelRequestError(
                    "Ollama adapter currently supports text content only"
                )

            content = "\n".join(
                part.text for part in message.content if isinstance(part, TextContent)
            )

            normalized_message: dict[str, object] = {
                "role": role,
                "content": content,
            }

            if message.role == MessageRole.TOOL and message.name:
                normalized_message["tool_name"] = message.name

            if message.tool_calls:
                normalized_message["tool_calls"] = [
                    {
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": dict(call["arguments"]),
                        },
                    }
                    for call in message.tool_calls
                ]

            messages.append(normalized_message)

        payload: dict[str, object] = {
            "model": request.model,
            "messages": messages,
            "stream": False,
        }

        options: dict[str, object] = {}
        generation = request.generation

        if generation.temperature is not None:
            options["temperature"] = generation.temperature

        if generation.top_p is not None:
            options["top_p"] = generation.top_p

        if generation.max_output_tokens is not None:
            options["num_predict"] = generation.max_output_tokens

        if generation.stop:
            options["stop"] = list(generation.stop)

        if generation.seed is not None:
            options["seed"] = generation.seed

        if options:
            payload["options"] = options

        reasoning = request.reasoning

        if reasoning.include_summary:
            raise ModelRequestError(
                "Ollama does not provide a supported reasoning-summary option"
            )

        if reasoning.enabled is not None:
            if reasoning.enabled:
                payload["think"] = reasoning.effort or True
            else:
                payload["think"] = False
        elif reasoning.effort is not None:
            payload["think"] = reasoning.effort

        if request.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": dict(tool.parameters_schema),
                    },
                }
                for tool in request.tools
            ]

        return payload

    @staticmethod
    def _parse_chat_response(
        data: object,
        requested_model: str,
    ) -> ModelResponse:
        """Convert an Ollama chat response into a normalized response."""

        if not isinstance(data, dict):
            raise ModelResponseError("Ollama response must be a JSON object")

        raw_message = data.get("message")

        if not isinstance(raw_message, dict):
            raise ModelResponseError("Ollama response is missing its message object")

        content = raw_message.get("content", "")

        if not isinstance(content, str):
            raise ModelResponseError("Ollama assistant content must be a string")

        tool_calls = OllamaAdapter._parse_tool_calls(raw_message.get("tool_calls", []))

        message = (
            Message(
                role=MessageRole.ASSISTANT,
                content=content,
            )
            if content.strip()
            else None
        )

        if message is None and not tool_calls:
            raise ModelResponseError(
                "Ollama returned neither assistant content nor tool calls"
            )

        raw_model = data.get("model", requested_model)

        if not isinstance(raw_model, str) or not raw_model.strip():
            raise ModelResponseError("Ollama returned an invalid model name")

        return ModelResponse(
            provider="ollama",
            model=raw_model,
            message=message,
            finish_reason=OllamaAdapter._parse_finish_reason(
                data.get("done_reason"),
                has_tool_calls=bool(tool_calls),
            ),
            tool_calls=tool_calls,
            usage=OllamaAdapter._parse_usage(data),
            metrics=OllamaAdapter._parse_metrics(data),
        )

    @staticmethod
    def _parse_tool_calls(
        raw_tool_calls: object,
    ) -> tuple[ToolCall, ...]:
        """Normalize Ollama tool-call objects."""

        if not isinstance(raw_tool_calls, list):
            raise ModelResponseError("Ollama tool_calls must be a list")

        tool_calls: list[ToolCall] = []

        for item in raw_tool_calls:
            if not isinstance(item, dict):
                raise ModelResponseError("Ollama tool call must be an object")

            function = item.get("function")

            if not isinstance(function, dict):
                raise ModelResponseError(
                    "Ollama tool call is missing its function object"
                )

            name = function.get("name")
            arguments = function.get("arguments", {})

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    "Ollama tool call has an invalid function name"
                )

            if not isinstance(arguments, Mapping):
                raise ModelResponseError("Ollama tool call arguments must be an object")

            tool_calls.append(
                ToolCall(
                    id=f"ollama_{uuid4().hex}",
                    name=name,
                    arguments=cast(
                        Mapping[str, JSONValue],
                        dict(arguments),
                    ),
                )
            )

        return tuple(tool_calls)

    @staticmethod
    def _parse_usage(data: dict[str, object]) -> ModelUsage | None:
        """Normalize token usage reported by Ollama."""

        input_tokens = data.get("prompt_eval_count")
        output_tokens = data.get("eval_count")

        for name, value in (
            ("prompt_eval_count", input_tokens),
            ("eval_count", output_tokens),
        ):
            if value is not None:
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ModelResponseError(f"Invalid Ollama token count: {name}")

        if input_tokens is None and output_tokens is None:
            return None

        total_tokens = (
            input_tokens + output_tokens
            if input_tokens is not None and output_tokens is not None
            else None
        )

        return ModelUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _parse_metrics(
        data: dict[str, object],
        *,
        time_to_first_token: float | None = None,
    ) -> ModelMetrics | None:
        """Normalize performance metrics reported by Ollama."""

        def duration_seconds(key: str) -> float | None:
            value = data.get(key)

            if value is None:
                return None

            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ModelResponseError(f"Invalid Ollama metric: {key}")

            return value / 1_000_000_000

        total_duration = duration_seconds("total_duration")
        load_duration = duration_seconds("load_duration")
        prompt_eval_duration = duration_seconds("prompt_eval_duration")
        generation_duration = duration_seconds("eval_duration")

        output_tokens = data.get("eval_count")

        if output_tokens is not None:
            if (
                not isinstance(output_tokens, int)
                or isinstance(output_tokens, bool)
                or output_tokens < 0
            ):
                raise ModelResponseError("Invalid Ollama output token count")

        tokens_per_second = None

        if (
            output_tokens is not None
            and output_tokens > 0
            and generation_duration is not None
            and generation_duration > 0
        ):
            tokens_per_second = output_tokens / generation_duration

        if all(
            value is None
            for value in (
                time_to_first_token,
                total_duration,
                load_duration,
                prompt_eval_duration,
                generation_duration,
                tokens_per_second,
            )
        ):
            return None

        return ModelMetrics(
            time_to_first_token=time_to_first_token,
            total_duration=total_duration,
            load_duration=load_duration,
            prompt_eval_duration=prompt_eval_duration,
            generation_duration=generation_duration,
            output_tokens_per_second=tokens_per_second,
        )

    @staticmethod
    def _parse_finish_reason(
        reason: object,
        *,
        has_tool_calls: bool,
    ) -> FinishReason:
        """Normalize Ollama completion reasons."""

        if has_tool_calls:
            return FinishReason.TOOL_CALLS

        if reason == "stop":
            return FinishReason.STOP

        if isinstance(reason, str) and reason in {"length", "max_tokens"}:
            return FinishReason.LENGTH

        if reason == "content_filter":
            return FinishReason.CONTENT_FILTER

        return FinishReason.OTHER

    @staticmethod
    def _extract_context_window(
        data: dict[str, object],
    ) -> int | None:
        """Find a context length in Ollama model metadata."""

        model_info = data.get("model_info")

        if not isinstance(model_info, dict):
            return None

        for key, value in model_info.items():
            if (
                isinstance(key, str)
                and key.endswith(".context_length")
                and isinstance(value, int)
                and not isinstance(value, bool)
                and value > 0
            ):
                return value

        return None

    @staticmethod
    def _raise_for_status(
        response: httpx.Response,
    ) -> None:
        """Translate Ollama HTTP errors into normalized SDK errors."""

        if response.status_code == 404:
            raise ModelNotFoundError("Requested Ollama model was not found")

        if response.status_code in {400, 422}:
            raise ModelRequestError(f"Ollama rejected the request: {response.text}")

        if response.status_code >= 500:
            raise ModelConnectionError(
                f"Ollama server returned HTTP {response.status_code}"
            )

        try:
            response.raise_for_status()

        except httpx.HTTPStatusError as exc:
            raise ModelError(f"Ollama returned HTTP {response.status_code}") from exc
ollama adapter
```

Now update the examples