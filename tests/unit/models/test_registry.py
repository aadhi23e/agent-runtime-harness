"""Tests for the model provider registry."""

import pytest

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    ModelCapabilities,
    ModelProviderAlreadyRegisteredError,
    ModelProviderNotFoundError,
    ModelRegistry,
    ModelRequest,
    ModelResponse,
)


class FakeModelAdapter:
    """Fake adapter for registry tests."""

    def __init__(self, provider: str) -> None:
        self._provider = provider

    @property
    def provider(self) -> str:
        return self._provider

    async def generate(self, request: ModelRequest) -> ModelResponse:
        return ModelResponse(
            provider=self.provider,
            model=request.model,
            message=Message(
                role=MessageRole.ASSISTANT,
                content="Test response",
            ),
        )

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        return ModelCapabilities(supports_streaming=True)


def test_register_adapter() -> None:
    registry = ModelRegistry()
    adapter = FakeModelAdapter("ollama")

    registry.register(adapter)

    assert registry.has_provider("ollama")
    assert registry.get("ollama") is adapter


def test_register_normalizes_provider_name() -> None:
    registry = ModelRegistry()
    adapter = FakeModelAdapter("Ollama")

    registry.register(adapter)

    assert registry.has_provider("ollama")
    assert registry.has_provider("OLLAMA")
    assert registry.get("Ollama") is adapter


def test_register_multiple_providers() -> None:
    registry = ModelRegistry()
    ollama = FakeModelAdapter("ollama")
    llama_cpp = FakeModelAdapter("llama_cpp")

    registry.register(ollama)
    registry.register(llama_cpp)

    assert registry.providers() == ("ollama", "llama_cpp")


def test_register_rejects_duplicate_provider() -> None:
    registry = ModelRegistry()

    registry.register(FakeModelAdapter("ollama"))

    with pytest.raises(ModelProviderAlreadyRegisteredError):
        registry.register(FakeModelAdapter("ollama"))


def test_register_can_replace_existing_adapter() -> None:
    registry = ModelRegistry()
    original = FakeModelAdapter("ollama")
    replacement = FakeModelAdapter("ollama")

    registry.register(original)
    registry.register(replacement, replace=True)

    assert registry.get("ollama") is replacement


def test_get_unknown_provider_raises_error() -> None:
    registry = ModelRegistry()

    with pytest.raises(ModelProviderNotFoundError, match="unknown"):
        registry.get("unknown")


def test_unregister_provider() -> None:
    registry = ModelRegistry()
    adapter = FakeModelAdapter("ollama")

    registry.register(adapter)

    removed = registry.unregister("ollama")

    assert removed is adapter
    assert registry.has_provider("ollama") is False
    assert registry.providers() == ()


def test_unregister_unknown_provider_raises_error() -> None:
    registry = ModelRegistry()

    with pytest.raises(ModelProviderNotFoundError, match="unknown"):
        registry.unregister("unknown")


def test_has_provider_returns_false_for_unknown_provider() -> None:
    registry = ModelRegistry()

    assert registry.has_provider("ollama") is False


@pytest.mark.parametrize("provider", ["", " ", "\t"])
def test_get_rejects_empty_provider_name(provider: str) -> None:
    registry = ModelRegistry()

    with pytest.raises(ValueError, match="provider"):
        registry.get(provider)


@pytest.mark.parametrize("provider", ["", " ", "\t"])
def test_unregister_rejects_empty_provider_name(provider: str) -> None:
    registry = ModelRegistry()

    with pytest.raises(ValueError, match="provider"):
        registry.unregister(provider)


def test_register_rejects_empty_adapter_provider() -> None:
    registry = ModelRegistry()
    adapter = FakeModelAdapter(" ")

    with pytest.raises(ValueError, match="adapter provider"):
        registry.register(adapter)
