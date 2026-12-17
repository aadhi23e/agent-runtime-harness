"""Tests for single-request agent model execution."""

from collections.abc import AsyncIterator

import pytest

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import (
    FinishReason,
    ModelRegistry,
    ModelResponse,
)
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest
from agent_runtime.models.streaming import ModelStreamEvent
from agent_runtime.runtime import (
    AgentConfigurationError,
    AgentExecutor,
    AgentModelExecutionError,
    AgentRunConfig,
)


class FakeModelAdapter:
    """Minimal adapter for runtime tests."""

    provider = "test-provider"

    def __init__(self, response: ModelResponse | None = None) -> None:
        self.response = response
        self.request: ModelRequest | None = None
        self.error: Exception | None = None

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.request = request

        if self.error is not None:
            raise self.error

        assert self.response is not None
        return self.response

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        raise NotImplementedError

    def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        raise NotImplementedError


def make_response(content: str = "Hello!") -> ModelResponse:
    return ModelResponse(
        provider="test-provider",
        model="test-model",
        message=Message(
            role=MessageRole.ASSISTANT,
            content=content,
        ),
        finish_reason=FinishReason.STOP,
    )


def make_executor(
    adapter: FakeModelAdapter,
) -> AgentExecutor:
    registry = ModelRegistry()
    registry.register(adapter)

    context_builder = ContextBuilder(ApproximateTokenCounter())

    return AgentExecutor(
        model_registry=registry,
        context_builder=context_builder,
    )


@pytest.mark.asyncio
async def test_execute_sends_request_to_registered_provider() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    config = AgentRunConfig(
        provider="test-provider",
        model="test-model",
    )
    messages = [
        Message(
            role=MessageRole.USER,
            content="Hello",
        )
    ]

    response = await executor.execute(config, messages)

    assert response.message is not None
    assert response.message.content[0].text == "Hello!"

    assert adapter.request is not None
    assert adapter.request.model == "test-model"
    assert adapter.request.messages == tuple(messages)


@pytest.mark.asyncio
async def test_execute_passes_instructions_to_context_builder() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    config = AgentRunConfig(
        provider="test-provider",
        model="test-model",
    )
    messages = [
        Message(
            role=MessageRole.USER,
            content="Explain context construction.",
        )
    ]

    await executor.execute(
        config,
        messages,
        system_instructions="You are a helpful assistant.",
        developer_instructions="Be concise.",
    )

    assert adapter.request is not None

    request_messages = adapter.request.messages

    assert request_messages[0].role == MessageRole.SYSTEM
    assert request_messages[1].role == MessageRole.DEVELOPER
    assert request_messages[2] == messages[0]


@pytest.mark.asyncio
async def test_execute_uses_generation_and_reasoning_configuration() -> None:
    from agent_runtime.models import GenerationConfig, ReasoningConfig

    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    generation = GenerationConfig(
        temperature=0.4,
        max_output_tokens=256,
    )
    reasoning = ReasoningConfig(enabled=False)

    config = AgentRunConfig(
        provider="test-provider",
        model="test-model",
        generation=generation,
        reasoning=reasoning,
    )

    await executor.execute(
        config,
        [Message(role=MessageRole.USER, content="Hello")],
    )

    assert adapter.request is not None
    assert adapter.request.generation == generation
    assert adapter.request.reasoning == reasoning


@pytest.mark.asyncio
async def test_execute_requires_provider() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    config = AgentRunConfig(model="test-model")
    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    with pytest.raises(AgentConfigurationError, match="provider"):
        await executor.execute(config, messages)


@pytest.mark.asyncio
async def test_execute_wraps_adapter_errors() -> None:
    adapter = FakeModelAdapter(response=make_response())
    adapter.error = RuntimeError("Provider unavailable")

    executor = make_executor(adapter)

    config = AgentRunConfig(
        provider="test-provider",
        model="test-model",
    )
    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    with pytest.raises(AgentModelExecutionError) as exc_info:
        await executor.execute(config, messages)

    assert isinstance(exc_info.value.__cause__, RuntimeError)


@pytest.mark.asyncio
async def test_execute_rejects_invalid_adapter_response() -> None:
    class InvalidResponseAdapter(FakeModelAdapter):
        async def generate(self, request: ModelRequest) -> ModelResponse:
            self.request = request
            return "not a model response"  # type: ignore[return-value]

    adapter = InvalidResponseAdapter()
    executor = make_executor(adapter)

    config = AgentRunConfig(
        provider="test-provider",
        model="test-model",
    )
    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    with pytest.raises(AgentModelExecutionError, match="invalid response"):
        await executor.execute(config, messages)
