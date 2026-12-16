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
