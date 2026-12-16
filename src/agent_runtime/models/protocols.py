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
