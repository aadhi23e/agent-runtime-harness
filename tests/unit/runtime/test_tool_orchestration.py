"""Tests for model and tool orchestration."""

from collections.abc import Sequence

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
    ToolCall,
    ToolDefinition,
)
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest
from agent_runtime.runtime import (
    AgentExecutor,
    AgentRunConfig,
    AgentStepLimitExceededError,
)
from agent_runtime.tools import ToolExecutor, ToolRegistry


class FakeModelAdapter:
    """Fake model adapter returning predefined responses."""

    provider = "test-provider"

    def __init__(self, responses: Sequence[ModelResponse]) -> None:
        self.responses = list(responses)
        self.requests: list[ModelRequest] = []

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)

        if not self.responses:
            raise RuntimeError("No fake responses remaining")

        return self.responses.pop(0)

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        raise NotImplementedError


def make_response(content: str) -> ModelResponse:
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
    tool_registry: ToolRegistry,
) -> AgentExecutor:
    model_registry = ModelRegistry()
    model_registry.register(adapter)

    return AgentExecutor(
        model_registry=model_registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        tool_registry=tool_registry,
        tool_executor=ToolExecutor(tool_registry),
    )


@pytest.mark.asyncio
async def test_model_tool_model_cycle() -> None:
    tool_registry = ToolRegistry()

    tool_registry.register(
        ToolDefinition(
            name="add",
            description="Add two numbers.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        ),
        lambda a, b: a + b,
    )

    adapter = FakeModelAdapter(
        responses=[
            ModelResponse(
                provider="test-provider",
                model="test-model",
                tool_calls=(
                    ToolCall(
                        id="call_1",
                        name="add",
                        arguments={"a": 10, "b": 20},
                    ),
                ),
                finish_reason=FinishReason.TOOL_CALLS,
            ),
            make_response("The result is 30."),
        ]
    )

    executor = make_executor(adapter, tool_registry)

    response = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
        ),
        [
            Message(
                role=MessageRole.USER,
                content="What is 10 + 20?",
            )
        ],
    )

    assert response.message is not None
    assert response.message.content[0].text == "The result is 30."
    assert len(adapter.requests) == 2

    # The tool definition was supplied to the first model request.
    assert len(adapter.requests[0].tools) == 1
    assert adapter.requests[0].tools[0].name == "add"

    # The second request contains the assistant tool call and tool result.
    second_messages = adapter.requests[1].messages

    assistant_tool_message = next(
        message
        for message in second_messages
        if message.role == MessageRole.ASSISTANT and message.tool_calls
    )
    tool_result_message = next(
        message for message in second_messages if message.role == MessageRole.TOOL
    )

    assert assistant_tool_message.tool_calls[0]["id"] == "call_1"
    assert tool_result_message.tool_call_id == "call_1"
    assert tool_result_message.name == "add"
    assert tool_result_message.content[0].text == "30"


@pytest.mark.asyncio
async def test_multiple_tool_calls_are_executed() -> None:
    tool_registry = ToolRegistry()
    executed: list[str] = []

    def first_tool() -> str:
        executed.append("first")
        return "first result"

    def second_tool() -> str:
        executed.append("second")
        return "second result"

    tool_registry.register(
        ToolDefinition(
            name="first_tool",
            parameters_schema={"type": "object"},
        ),
        first_tool,
    )
    tool_registry.register(
        ToolDefinition(
            name="second_tool",
            parameters_schema={"type": "object"},
        ),
        second_tool,
    )

    adapter = FakeModelAdapter(
        responses=[
            ModelResponse(
                provider="test-provider",
                model="test-model",
                tool_calls=(
                    ToolCall(id="call_1", name="first_tool"),
                    ToolCall(id="call_2", name="second_tool"),
                ),
                finish_reason=FinishReason.TOOL_CALLS,
            ),
            make_response("Both tools completed."),
        ]
    )

    executor = make_executor(adapter, tool_registry)

    await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
        ),
        [Message(role=MessageRole.USER, content="Run both tools.")],
    )

    assert executed == ["first", "second"]
    assert len(adapter.requests) == 2

    tool_messages = [
        message
        for message in adapter.requests[1].messages
        if message.role == MessageRole.TOOL
    ]

    assert len(tool_messages) == 2
    assert {message.tool_call_id for message in tool_messages} == {
        "call_1",
        "call_2",
    }


@pytest.mark.asyncio
async def test_tool_execution_failure_is_returned_to_model() -> None:
    tool_registry = ToolRegistry()

    def failing_tool() -> None:
        raise RuntimeError("Something went wrong")

    tool_registry.register(
        ToolDefinition(
            name="failing_tool",
            parameters_schema={"type": "object"},
        ),
        failing_tool,
    )

    adapter = FakeModelAdapter(
        responses=[
            ModelResponse(
                provider="test-provider",
                model="test-model",
                tool_calls=(ToolCall(id="call_1", name="failing_tool"),),
                finish_reason=FinishReason.TOOL_CALLS,
            ),
            make_response("The tool failed, but I can continue."),
        ]
    )

    executor = make_executor(adapter, tool_registry)

    response = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
        ),
        [Message(role=MessageRole.USER, content="Run the tool.")],
    )

    assert response.message is not None

    tool_message = next(
        message
        for message in adapter.requests[1].messages
        if message.role == MessageRole.TOOL
    )

    assert "error" in tool_message.content[0].text


@pytest.mark.asyncio
async def test_tool_loop_respects_max_steps() -> None:
    tool_registry = ToolRegistry()

    tool_registry.register(
        ToolDefinition(
            name="repeat",
            parameters_schema={"type": "object"},
        ),
        lambda: "done",
    )

    adapter = FakeModelAdapter(
        responses=[
            ModelResponse(
                provider="test-provider",
                model="test-model",
                tool_calls=(ToolCall(id=f"call_{index}", name="repeat"),),
                finish_reason=FinishReason.TOOL_CALLS,
            )
            for index in range(3)
        ]
    )

    executor = make_executor(adapter, tool_registry)

    with pytest.raises(AgentStepLimitExceededError):
        await executor.execute(
            AgentRunConfig(
                provider="test-provider",
                model="test-model",
                max_steps=2,
            ),
            [Message(role=MessageRole.USER, content="Keep using the tool.")],
        )

    assert len(adapter.requests) == 2
