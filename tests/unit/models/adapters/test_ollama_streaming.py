"""Tests for Ollama streaming."""

import httpx
import pytest

from agent_runtime.context import Message, MessageRole
from agent_runtime.models.adapters.ollama import OllamaAdapter
from agent_runtime.models.contracts import ModelRequest
from agent_runtime.models.streaming import (
    ModelStreamEvent,
    StreamEventType,
)


def create_streaming_adapter(
    content: str,
) -> tuple[OllamaAdapter, httpx.AsyncClient]:
    """Create an Ollama adapter with a mocked streaming response."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(
            200,
            content=content.encode(),
            headers={"content-type": "application/x-ndjson"},
        )

    client = httpx.AsyncClient(
        base_url="http://test",
        transport=httpx.MockTransport(handler),
    )

    return OllamaAdapter(http_client=client), client


@pytest.mark.asyncio
async def test_stream_emits_text_and_completion_events() -> None:
    """Text chunks should become normalized streaming events."""

    content = (
        '{"message":{"role":"assistant","content":"Hello "},"done":false}\n'
        '{"message":{"role":"assistant","content":"world!"},'
        '"done":true,"done_reason":"stop",'
        '"prompt_eval_count":10,"eval_count":5}\n'
    )

    adapter, client = create_streaming_adapter(content)

    try:
        events = [
            event
            async for event in adapter.stream(
                ModelRequest(
                    model="test-model",
                    messages=[
                        Message(
                            role=MessageRole.USER,
                            content="Say hello",
                        )
                    ],
                )
            )
        ]

        assert [event.type for event in events] == [
            StreamEventType.MESSAGE_START,
            StreamEventType.TEXT_DELTA,
            StreamEventType.TEXT_DELTA,
            StreamEventType.USAGE,
            StreamEventType.METRICS,
            StreamEventType.MESSAGE_END,
        ]

        assert events[1].text == "Hello "
        assert events[2].text == "world!"

        assert events[3].usage is not None
        assert events[3].usage.input_tokens == 10
        assert events[3].usage.output_tokens == 5

        assert events[4].metrics is not None
        assert events[4].metrics.time_to_first_token is not None

        assert events[5].finish_reason is not None
        assert events[5].finish_reason.value == "stop"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_emits_completed_tool_call() -> None:
    """Tool calls should be accumulated and emitted as complete calls."""

    content = (
        '{"message":{"role":"assistant","content":"","tool_calls":['
        '{"function":{"name":"calculator",'
        '"arguments":{"expression":"2 + 2"}}}]},'
        '"done":true,"done_reason":"stop"}\n'
    )

    adapter, client = create_streaming_adapter(content)

    try:
        events = [
            event
            async for event in adapter.stream(
                ModelRequest(
                    model="test-model",
                    messages=[
                        Message(
                            role=MessageRole.USER,
                            content="Calculate 2 + 2",
                        )
                    ],
                )
            )
        ]

        delta_events = [
            event for event in events if event.type == StreamEventType.TOOL_CALL_DELTA
        ]

        complete_events = [
            event
            for event in events
            if event.type == StreamEventType.TOOL_CALL_COMPLETE
        ]

        assert delta_events
        assert len(complete_events) == 1

        tool_call = complete_events[0].tool_call
        assert tool_call is not None
        assert tool_call.name == "calculator"
        assert tool_call.arguments == {"expression": "2 + 2"}

        assert events[-1].type == StreamEventType.MESSAGE_END
        assert events[-1].finish_reason is not None
        assert events[-1].finish_reason.value == "tool_calls"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_rejects_invalid_json() -> None:
    """Malformed NDJSON chunks should raise ModelResponseError."""

    from agent_runtime.models.errors import ModelResponseError

    adapter, client = create_streaming_adapter("{invalid-json}\n")

    try:
        with pytest.raises(ModelResponseError):
            async for _ in adapter.stream(
                ModelRequest(
                    model="test-model",
                    messages=[
                        Message(
                            role=MessageRole.USER,
                            content="Hello",
                        )
                    ],
                )
            ):
                pass
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_stream_does_not_emit_empty_text_deltas() -> None:
    """Empty content chunks should not produce text events."""

    content = (
        '{"message":{"role":"assistant","content":""},"done":false}\n'
        '{"message":{"role":"assistant","content":"Done"},'
        '"done":true,"done_reason":"stop"}\n'
    )

    adapter, client = create_streaming_adapter(content)

    try:
        events: list[ModelStreamEvent] = [
            event
            async for event in adapter.stream(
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
        ]

        text_events = [
            event for event in events if event.type == StreamEventType.TEXT_DELTA
        ]

        assert len(text_events) == 1
        assert text_events[0].text == "Done"
    finally:
        await client.aclose()


def test_parse_metrics() -> None:
    data = {
        "total_duration": 3_000_000_000,
        "load_duration": 200_000_000,
        "prompt_eval_duration": 800_000_000,
        "eval_duration": 2_000_000_000,
        "eval_count": 80,
    }

    metrics = OllamaAdapter._parse_metrics(data)

    assert metrics.total_duration == 3.0
    assert metrics.load_duration == 0.2
    assert metrics.prompt_eval_duration == 0.8
    assert metrics.generation_duration == 2.0
    assert metrics.output_tokens_per_second == 40.0
