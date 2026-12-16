"""Tests for the llama.cpp model adapter."""

import json

import httpx
import pytest

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    FinishReason,
    GenerationConfig,
    LlamaCppAdapter,
    ModelRequest,
    ModelResponse,
    ModelUsage,
    ToolCall,
    ToolDefinition,
)
from agent_runtime.models.errors import (
    ModelNotFoundError,
    ModelRequestError,
    ModelResponseError,
)


def create_adapter(
    handler: httpx.MockTransport,
) -> LlamaCppAdapter:
    """Create an adapter backed by a mock HTTP transport."""

    client = httpx.AsyncClient(
        base_url="http://test",
        transport=handler,
    )

    return LlamaCppAdapter(http_client=client)


@pytest.mark.asyncio
async def test_generate_returns_normalized_response() -> None:
    """Generate should normalize an OpenAI-compatible response."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"

        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Hello from llama.cpp!",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 8,
                    "total_tokens": 20,
                },
            },
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        response = await adapter.generate(
            ModelRequest(
                model="test-model",
                messages=[
                    Message(
                        role=MessageRole.USER,
                        content="Hello!",
                    )
                ],
            )
        )

        assert isinstance(response, ModelResponse)
        assert response.provider == "llama_cpp"
        assert response.model == "test-model"
        assert response.message is not None
        assert response.message.content[0].text == "Hello from llama.cpp!"
        assert response.finish_reason == FinishReason.STOP
        assert response.usage == ModelUsage(
            input_tokens=12,
            output_tokens=8,
            total_tokens=20,
        )
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_generate_sends_generation_configuration() -> None:
    """Generation settings should map to the OpenAI-compatible payload."""

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)

        assert payload["temperature"] == 0.7
        assert payload["top_p"] == 0.9
        assert payload["max_tokens"] == 128
        assert payload["stop"] == ["END"]
        assert payload["seed"] == 42

        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Configured response",
                        },
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        await adapter.generate(
            ModelRequest(
                model="test-model",
                messages=[
                    Message(
                        role=MessageRole.USER,
                        content="Test configuration",
                    )
                ],
                generation=GenerationConfig(
                    temperature=0.7,
                    top_p=0.9,
                    max_output_tokens=128,
                    stop=("END",),
                    seed=42,
                ),
            )
        )
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_generate_normalizes_tool_calls() -> None:
    """Tool calls should be normalized from OpenAI-compatible responses."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_123",
                                    "type": "function",
                                    "function": {
                                        "name": "calculator",
                                        "arguments": '{"expression": "2 + 2"}',
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
            },
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        response = await adapter.generate(
            ModelRequest(
                model="test-model",
                messages=[
                    Message(
                        role=MessageRole.USER,
                        content="What is 2 + 2?",
                    )
                ],
                tools=[
                    ToolDefinition(
                        name="calculator",
                        description="Evaluate a mathematical expression.",
                        parameters_schema={
                            "type": "object",
                            "properties": {
                                "expression": {"type": "string"},
                            },
                            "required": ["expression"],
                        },
                    )
                ],
            )
        )

        assert response.message is None
        assert response.finish_reason == FinishReason.TOOL_CALLS
        assert response.tool_calls == (
            ToolCall(
                id="call_123",
                name="calculator",
                arguments={"expression": "2 + 2"},
            ),
        )
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_get_capabilities_returns_adapter_capabilities() -> None:
    """Capabilities should be returned for an available model."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/models"

        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": [
                    {
                        "id": "test-model",
                        "object": "model",
                    }
                ],
            },
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        capabilities = await adapter.get_capabilities("test-model")

        assert capabilities.supports_streaming is True
        assert capabilities.supports_tool_calling is True
        assert capabilities.supports_vision is False
        assert capabilities.supports_json_mode is False
        assert capabilities.context_window_tokens is None
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_get_capabilities_raises_when_model_is_missing() -> None:
    """Unknown models should raise ModelNotFoundError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": []},
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        with pytest.raises(ModelNotFoundError):
            await adapter.get_capabilities("missing-model")
    finally:
        await adapter._client.aclose()


@pytest.mark.asyncio
async def test_generate_maps_bad_request_to_model_request_error() -> None:
    """HTTP 400 should become a normalized request error."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            text="Invalid request",
        )

    adapter = create_adapter(httpx.MockTransport(handler))

    try:
        with pytest.raises(ModelRequestError):
            await adapter.generate(
                ModelRequest(
                    model="test-model",
                    messages=[
                        Message(
                            role=MessageRole.USER,
                            content="Hello",
                        )
                    ],
                )
            )
    finally:
        await adapter._client.aclose()


def test_parse_invalid_tool_arguments_raises_response_error() -> None:
    """Malformed tool arguments should not be accepted."""

    data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_123",
                            "function": {
                                "name": "calculator",
                                "arguments": "{invalid-json}",
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ]
    }

    with pytest.raises(ModelResponseError):
        LlamaCppAdapter._parse_chat_response(data, "test-model")
