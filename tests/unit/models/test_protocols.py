"""Tests for model adapter protocols."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    ModelAdapter,
    ModelCapabilities,
    ModelRequest,
    ModelResponse,
)


class FakeModelAdapter:
    """Minimal adapter implementation for protocol testing."""

    @property
    def provider(self) -> str:
        return "fake"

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
        return ModelCapabilities(
            supports_streaming=True,
            supports_tool_calling=True,
            context_window_tokens=8192,
        )


def test_fake_adapter_exposes_provider() -> None:
    adapter: ModelAdapter = FakeModelAdapter()

    assert adapter.provider == "fake"


def test_fake_adapter_generates_normalized_response() -> None:
    adapter: ModelAdapter = FakeModelAdapter()

    request = ModelRequest(
        model="test-model",
        messages=[
            Message(
                role=MessageRole.USER,
                content="Hello",
            )
        ],
    )

    response = asyncio.run(adapter.generate(request))

    assert response.provider == "fake"
    assert response.model == "test-model"
    assert response.message is not None
    assert response.message.content[0].text == "Test response"


def test_fake_adapter_reports_capabilities() -> None:
    adapter: ModelAdapter = FakeModelAdapter()

    capabilities = asyncio.run(adapter.get_capabilities("test-model"))

    assert capabilities.supports_streaming is True
    assert capabilities.supports_tool_calling is True
    assert capabilities.context_window_tokens == 8192
