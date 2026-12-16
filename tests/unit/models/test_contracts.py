"""Tests for normalized model contracts."""

import pytest

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    FinishReason,
    GenerationConfig,
    ModelRequest,
    ModelResponse,
    ModelUsage,
    ToolCall,
    ToolDefinition,
)


def test_generation_config_defaults() -> None:
    config = GenerationConfig()

    assert config.temperature is None
    assert config.top_p is None
    assert config.max_output_tokens is None
    assert config.stop == ()
    assert config.seed is None


def test_generation_config_valid_values() -> None:
    config = GenerationConfig(
        temperature=0.7,
        top_p=0.9,
        max_output_tokens=512,
        stop=("END",),
        seed=42,
    )

    assert config.temperature == 0.7
    assert config.top_p == 0.9
    assert config.max_output_tokens == 512
    assert config.stop == ("END",)
    assert config.seed == 42


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"temperature": -0.1}, "temperature"),
        ({"temperature": 2.1}, "temperature"),
        ({"top_p": -0.1}, "top_p"),
        ({"top_p": 1.1}, "top_p"),
        ({"max_output_tokens": 0}, "max_output_tokens"),
        ({"stop": ("",)}, "stop"),
    ],
)
def test_generation_config_rejects_invalid_values(
    kwargs: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        GenerationConfig(**kwargs)  # type: ignore[arg-type]


def test_model_usage() -> None:
    usage = ModelUsage(
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )

    assert usage.is_complete is True


def test_model_usage_can_be_incomplete() -> None:
    usage = ModelUsage(input_tokens=100)

    assert usage.is_complete is False
    assert usage.output_tokens is None


def test_model_usage_rejects_negative_tokens() -> None:
    with pytest.raises(ValueError, match="input_tokens"):
        ModelUsage(input_tokens=-1)


def test_tool_call() -> None:
    call = ToolCall(
        id="call_123",
        name="calculator",
        arguments={"expression": "2 + 2"},
    )

    assert call.id == "call_123"
    assert call.name == "calculator"
    assert call.arguments["expression"] == "2 + 2"


def test_tool_call_rejects_empty_name() -> None:
    with pytest.raises(ValueError, match="name"):
        ToolCall(id="call_123", name=" ")


def test_tool_definition() -> None:
    tool = ToolDefinition(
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

    assert tool.name == "calculator"
    assert tool.parameters_schema["type"] == "object"


def test_model_request() -> None:
    message = Message(
        role=MessageRole.USER,
        content="Explain Python decorators.",
    )

    request = ModelRequest(
        model="llama3.2:3b",
        messages=[message],
        generation=GenerationConfig(temperature=0.7),
    )

    assert request.model == "llama3.2:3b"
    assert request.messages == (message,)
    assert request.generation.temperature == 0.7


def test_model_request_normalizes_sequences_to_tuples() -> None:
    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(role=MessageRole.USER, content="Hello"),
        ],
    )

    assert isinstance(request.messages, tuple)
    assert isinstance(request.tools, tuple)


def test_model_request_rejects_empty_model() -> None:
    with pytest.raises(ValueError, match="model"):
        ModelRequest(
            model=" ",
            messages=[
                Message(role=MessageRole.USER, content="Hello"),
            ],
        )


def test_model_request_rejects_empty_messages() -> None:
    with pytest.raises(ValueError, match="messages"):
        ModelRequest(model="llama3.2:3b", messages=[])


def test_model_request_accepts_tool_definitions() -> None:
    tool = ToolDefinition(name="calculator")

    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(role=MessageRole.USER, content="Calculate 2 + 2"),
        ],
        tools=[tool],
    )

    assert request.tools == (tool,)


def test_model_response() -> None:
    response = ModelResponse(
        provider="ollama",
        model="llama3.2:3b",
        message=Message(
            role=MessageRole.ASSISTANT,
            content="Hello!",
        ),
        finish_reason=FinishReason.STOP,
        usage=ModelUsage(
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
        ),
    )

    assert response.provider == "ollama"
    assert response.model == "llama3.2:3b"
    assert response.finish_reason == FinishReason.STOP
    assert response.usage is not None
    assert response.usage.total_tokens == 15


def test_model_response_with_tool_calls() -> None:
    call = ToolCall(
        id="call_123",
        name="calculator",
        arguments={"expression": "2 + 2"},
    )

    response = ModelResponse(
        provider="ollama",
        model="llama3.2:3b",
        message=Message(
            role=MessageRole.ASSISTANT,
            content="Calling calculator.",
        ),
        finish_reason=FinishReason.TOOL_CALLS,
        tool_calls=(call,),
    )

    assert response.tool_calls == (call,)
    assert response.finish_reason == FinishReason.TOOL_CALLS
    assert response.message.role == MessageRole.ASSISTANT


def test_model_response_requires_assistant_message() -> None:
    with pytest.raises(ValueError, match="assistant"):
        ModelResponse(
            provider="ollama",
            model="llama3.2:3b",
            message=Message(
                role=MessageRole.USER,
                content="Hello",
            ),
        )
