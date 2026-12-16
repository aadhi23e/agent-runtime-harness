"""Tests for the Ollama model adapter."""

import asyncio

import httpx
import pytest

from agent_runtime.context import ImageContent, Message, MessageRole
from agent_runtime.models import (
    FinishReason,
    GenerationConfig,
    ModelConnectionError,
    ModelNotFoundError,
    ModelRequest,
    ModelRequestError,
    ModelResponseError,
    ModelTimeoutError,
    OllamaAdapter,
    ToolDefinition,
)


def make_adapter(
    handler: httpx.MockTransport,
) -> tuple[OllamaAdapter, httpx.AsyncClient]:
    client = httpx.AsyncClient(
        transport=handler,
        base_url="http://test-server",
    )
    return OllamaAdapter(http_client=client), client


def test_build_chat_payload() -> None:
    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(role=MessageRole.SYSTEM, content="Be helpful."),
            Message(role=MessageRole.DEVELOPER, content="Be concise."),
            Message(role=MessageRole.USER, content="Hello."),
        ],
        generation=GenerationConfig(
            temperature=0.7,
            top_p=0.9,
            max_output_tokens=512,
            stop=("END",),
            seed=42,
        ),
    )

    payload = OllamaAdapter._build_chat_payload(request)

    assert payload["model"] == "llama3.2:3b"
    assert payload["stream"] is False
    assert payload["messages"] == [
        {"role": "system", "content": "Be helpful."},
        {"role": "system", "content": "Be concise."},
        {"role": "user", "content": "Hello."},
    ]
    assert payload["options"] == {
        "temperature": 0.7,
        "top_p": 0.9,
        "num_predict": 512,
        "stop": ["END"],
        "seed": 42,
    }


def test_build_chat_payload_includes_tool_definitions() -> None:
    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(role=MessageRole.USER, content="Calculate 2 + 2."),
        ],
        tools=[
            ToolDefinition(
                name="calculator",
                description="Evaluate expressions.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string"},
                    },
                    "required": ["expression"],
                },
            ),
        ],
    )

    payload = OllamaAdapter._build_chat_payload(request)

    assert payload["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "Evaluate expressions.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string"},
                    },
                    "required": ["expression"],
                },
            },
        }
    ]


def test_build_chat_payload_preserves_tool_name() -> None:
    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(
                role=MessageRole.TOOL,
                name="calculator",
                tool_call_id="call_123",
                content="4",
            ),
        ],
    )

    payload = OllamaAdapter._build_chat_payload(request)

    assert payload["messages"] == [
        {
            "role": "tool",
            "content": "4",
            "tool_name": "calculator",
        }
    ]


def test_build_chat_payload_rejects_image_content() -> None:
    request = ModelRequest(
        model="llava",
        messages=[
            Message(
                role=MessageRole.USER,
                content=[
                    ImageContent(uri="file:///tmp/image.png"),
                ],
            ),
        ],
    )

    with pytest.raises(ModelRequestError, match="text content only"):
        OllamaAdapter._build_chat_payload(request)


def test_parse_normal_chat_response() -> None:
    response = OllamaAdapter._parse_chat_response(
        {
            "model": "llama3.2:3b",
            "message": {
                "role": "assistant",
                "content": "Hello!",
            },
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 20,
            "eval_count": 10,
        },
        "llama3.2:3b",
    )

    assert response.provider == "ollama"
    assert response.model == "llama3.2:3b"
    assert response.message is not None
    assert response.message.content[0].text == "Hello!"
    assert response.finish_reason == FinishReason.STOP
    assert response.usage is not None
    assert response.usage.input_tokens == 20
    assert response.usage.output_tokens == 10
    assert response.usage.total_tokens == 30


def test_parse_tool_call_response_without_text() -> None:
    response = OllamaAdapter._parse_chat_response(
        {
            "model": "llama3.2:3b",
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {
                            "name": "calculator",
                            "arguments": {"expression": "2 + 2"},
                        }
                    }
                ],
            },
            "done": True,
        },
        "llama3.2:3b",
    )

    assert response.message is None
    assert response.finish_reason == FinishReason.TOOL_CALLS
    assert len(response.tool_calls) == 1
    assert response.tool_calls[0].name == "calculator"
    assert response.tool_calls[0].arguments["expression"] == "2 + 2"


def test_parse_chat_response_rejects_empty_result() -> None:
    with pytest.raises(ModelResponseError, match="neither"):
        OllamaAdapter._parse_chat_response(
            {
                "model": "llama3.2:3b",
                "message": {
                    "role": "assistant",
                    "content": "",
                },
            },
            "llama3.2:3b",
        )


def test_generate_sends_request_and_normalizes_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "message": {
                    "role": "assistant",
                    "content": "Hello from Ollama.",
                },
                "done": True,
                "done_reason": "stop",
            },
        )

    adapter, client = make_adapter(httpx.MockTransport(handler))

    async def run() -> None:
        try:
            response = await adapter.generate(
                ModelRequest(
                    model="llama3.2:3b",
                    messages=[
                        Message(role=MessageRole.USER, content="Hello"),
                    ],
                )
            )
            assert response.provider == "ollama"
            assert response.message is not None
            assert response.message.content[0].text == "Hello from Ollama."
        finally:
            await client.aclose()

    asyncio.run(run())


def test_get_capabilities() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/show"
        return httpx.Response(
            200,
            json={
                "capabilities": ["completion", "tools", "vision"],
                "model_info": {
                    "llama.context_length": 8192,
                },
            },
        )

    adapter, client = make_adapter(httpx.MockTransport(handler))

    async def run() -> None:
        try:
            capabilities = await adapter.get_capabilities("llava")
            assert capabilities.supports_streaming is True
            assert capabilities.supports_tool_calling is True
            assert capabilities.supports_vision is True
            assert capabilities.supports_json_mode is False
            assert capabilities.context_window_tokens == 8192
        finally:
            await client.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (404, ModelNotFoundError),
        (400, ModelRequestError),
        (500, ModelConnectionError),
    ],
)
def test_generate_normalizes_http_errors(
    status_code: int,
    error_type: type[Exception],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text="Ollama error")

    adapter, client = make_adapter(httpx.MockTransport(handler))

    async def run() -> None:
        try:
            with pytest.raises(error_type):
                await adapter.generate(
                    ModelRequest(
                        model="llama3.2:3b",
                        messages=[
                            Message(role=MessageRole.USER, content="Hello"),
                        ],
                    )
                )
        finally:
            await client.aclose()

    asyncio.run(run())


def test_generate_normalizes_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Request timed out", request=request)

    adapter, client = make_adapter(httpx.MockTransport(handler))

    async def run() -> None:
        try:
            with pytest.raises(ModelTimeoutError):
                await adapter.generate(
                    ModelRequest(
                        model="llama3.2:3b",
                        messages=[
                            Message(role=MessageRole.USER, content="Hello"),
                        ],
                    )
                )
        finally:
            await client.aclose()

    asyncio.run(run())


def test_generate_normalizes_connection_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    adapter, client = make_adapter(httpx.MockTransport(handler))

    async def run() -> None:
        try:
            with pytest.raises(ModelConnectionError):
                await adapter.generate(
                    ModelRequest(
                        model="llama3.2:3b",
                        messages=[
                            Message(role=MessageRole.USER, content="Hello"),
                        ],
                    )
                )
        finally:
            await client.aclose()

    asyncio.run(run())
