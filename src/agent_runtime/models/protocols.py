"""Provider-independent model adapter protocols."""

from typing import Protocol

from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest, ModelResponse


class ModelAdapter(Protocol):
    """Interface that model provider adapters must implement."""

    @property
    def provider(self) -> str:
        """Return the provider identifier."""

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate a normalized model response."""

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        """Return capabilities for the specified model."""
