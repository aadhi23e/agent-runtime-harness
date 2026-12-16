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
