"""Tests for agent model execution and structured run results."""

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
    GenerationConfig,
    ModelRegistry,
    ModelResponse,
    ReasoningConfig,
    ToolDefinition,
)
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest, ToolCall
from agent_runtime.models.streaming import ModelStreamEvent
from agent_runtime.observability import (
    EventType,
    InMemoryEventRecorder,
    RuntimeEvent,
)
from agent_runtime.runtime import (
    AgentConfigurationError,
    AgentExecutor,
    AgentModelExecutionError,
    AgentRunConfig,
    AgentRunResult,
)
from agent_runtime.tools import ToolExecutor, ToolRegistry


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


class SequenceModelAdapter(FakeModelAdapter):
    """Fake adapter that returns a sequence of model responses."""

    def __init__(self, responses: list[ModelResponse]) -> None:
        super().__init__()
        self.responses = responses
        self.requests: list[ModelRequest] = []

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)

        if not self.responses:
            raise RuntimeError("No fake responses remaining")

        return self.responses.pop(0)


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


def make_executor(adapter: FakeModelAdapter) -> AgentExecutor:
    registry = ModelRegistry()
    registry.register(adapter)

    context_builder = ContextBuilder(ApproximateTokenCounter())

    return AgentExecutor(
        model_registry=registry,
        context_builder=context_builder,
    )


def make_config() -> AgentRunConfig:
    return AgentRunConfig(
        provider="test-provider",
        model="test-model",
    )


@pytest.mark.asyncio
async def test_execute_returns_structured_run_result() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    result = await executor.execute(make_config(), messages)

    assert isinstance(result, AgentRunResult)
    assert result.final_response.message is not None
    assert result.final_response.message.content[0].text == "Hello!"

    assert result.model_step_count == 1
    assert result.tool_calls_executed == 0
    assert result.successful_tool_calls == 0
    assert result.failed_tool_calls == 0

    assert len(result.steps) == 1
    assert result.steps[0].step_number == 1
    assert result.steps[0].response == result.final_response
    assert result.steps[0].tool_executions == ()


@pytest.mark.asyncio
async def test_execute_sends_request_to_registered_provider() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    await executor.execute(make_config(), messages)

    assert adapter.request is not None
    assert adapter.request.model == "test-model"
    assert adapter.request.messages == tuple(messages)


@pytest.mark.asyncio
async def test_execute_passes_instructions_to_context_builder() -> None:
    adapter = FakeModelAdapter(response=make_response())
    executor = make_executor(adapter)

    messages = [
        Message(
            role=MessageRole.USER,
            content="Explain context construction.",
        )
    ]

    await executor.execute(
        make_config(),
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

    with pytest.raises(AgentModelExecutionError) as exc_info:
        await executor.execute(
            make_config(),
            [Message(role=MessageRole.USER, content="Hello")],
        )

    assert isinstance(exc_info.value.__cause__, RuntimeError)


@pytest.mark.asyncio
async def test_execute_rejects_invalid_adapter_response() -> None:
    class InvalidResponseAdapter(FakeModelAdapter):
        async def generate(self, request: ModelRequest) -> ModelResponse:
            self.request = request
            return "not a model response"  # type: ignore[return-value]

    adapter = InvalidResponseAdapter()
    executor = make_executor(adapter)

    with pytest.raises(AgentModelExecutionError, match="invalid response"):
        await executor.execute(
            make_config(),
            [Message(role=MessageRole.USER, content="Hello")],
        )


@pytest.mark.asyncio
async def test_execute_records_tool_execution_and_follow_up_model_step() -> None:
    """Record a successful tool call and the model's follow-up response."""

    tool_call = ToolCall(
        id="call-1",
        name="multiply",
        arguments={"a": 19, "b": 23},
    )

    tool_request_response = ModelResponse(
        provider="test-provider",
        model="test-model",
        message=None,
        finish_reason=FinishReason.TOOL_CALLS,
        tool_calls=(tool_call,),
    )

    final_response = make_response("The result is 437.")

    adapter = SequenceModelAdapter([tool_request_response, final_response])

    model_registry = ModelRegistry()
    model_registry.register(adapter)

    tool_registry = ToolRegistry()

    def multiply(a: float, b: float) -> float:
        return a * b

    tool_registry.register(
        ToolDefinition(
            name="multiply",
            description="Multiply two numbers.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        ),
        multiply,
    )

    executor = AgentExecutor(
        model_registry=model_registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        tool_registry=tool_registry,
        tool_executor=ToolExecutor(tool_registry),
    )

    result = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
            max_steps=3,
        ),
        [Message(role=MessageRole.USER, content="Calculate 19 * 23.")],
    )

    assert result.final_response == final_response
    assert result.model_step_count == 2
    assert result.tool_calls_executed == 1
    assert result.successful_tool_calls == 1
    assert result.failed_tool_calls == 0

    first_step = result.steps[0]
    second_step = result.steps[1]

    assert first_step.step_number == 1
    assert first_step.response == tool_request_response
    assert len(first_step.tool_executions) == 1

    execution = first_step.tool_executions[0]
    assert execution.tool_name == "multiply"
    assert execution.success is True
    assert execution.result == 437.0

    assert second_step.step_number == 2
    assert second_step.response == final_response
    assert second_step.tool_executions == ()

    # The second model request must contain the tool result.
    second_request_messages = adapter.requests[1].messages

    assert second_request_messages[-1].role == MessageRole.TOOL
    assert second_request_messages[-1].tool_call_id == "call-1"
    assert second_request_messages[-1].content[0].text == "437"


@pytest.mark.asyncio
async def test_execute_records_failed_tool_execution() -> None:
    """Record argument validation failures and pass them back to the model."""

    tool_call = ToolCall(
        id="call-2",
        name="multiply",
        arguments={"a": "19", "b": "23"},
    )

    tool_request_response = ModelResponse(
        provider="test-provider",
        model="test-model",
        message=None,
        finish_reason=FinishReason.TOOL_CALLS,
        tool_calls=(tool_call,),
    )

    final_response = make_response("The calculation could not be completed.")

    adapter = SequenceModelAdapter([tool_request_response, final_response])

    model_registry = ModelRegistry()
    model_registry.register(adapter)

    tool_registry = ToolRegistry()

    tool_registry.register(
        ToolDefinition(
            name="multiply",
            description="Multiply two numbers.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        ),
        lambda a, b: float(a) * float(b),
    )

    executor = AgentExecutor(
        model_registry=model_registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        tool_registry=tool_registry,
        tool_executor=ToolExecutor(tool_registry),
    )

    result = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
            max_steps=3,
        ),
        [Message(role=MessageRole.USER, content="Calculate 19 * 23.")],
    )

    assert result.model_step_count == 2
    assert result.tool_calls_executed == 1
    assert result.successful_tool_calls == 0
    assert result.failed_tool_calls == 1

    execution = result.steps[0].tool_executions[0]

    assert execution.success is False
    assert execution.error_type is not None
    assert "Invalid arguments" in (execution.error_message or "")

    # The follow-up model request receives the tool error message.
    second_request_messages = adapter.requests[1].messages

    assert second_request_messages[-1].role == MessageRole.TOOL
    assert second_request_messages[-1].tool_call_id == "call-2"
    assert "Invalid arguments" in second_request_messages[-1].content[0].text


@pytest.mark.asyncio
async def test_executor_emits_run_and_model_events() -> None:
    recorder = InMemoryEventRecorder()

    adapter = FakeModelAdapter(response=make_response())
    registry = ModelRegistry()
    registry.register(adapter)

    executor = AgentExecutor(
        model_registry=registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        event_recorder=recorder,
    )

    messages = [
        Message(role=MessageRole.USER, content="Hello"),
    ]

    result = await executor.execute(make_config(), messages)

    event_types = [event.event_type for event in recorder.events]

    assert event_types == [
        EventType.RUN_STARTED,
        EventType.MODEL_CALL_STARTED,
        EventType.MODEL_CALL_COMPLETED,
        EventType.RUN_COMPLETED,
    ]

    assert result.model_step_count == 1

    run_ids = {event.run_id for event in recorder.events}
    assert len(run_ids) == 1

    step_ids = {event.step_id for event in recorder.events if event.step_id is not None}
    assert len(step_ids) == 1

    model_completed = recorder.events[2]
    assert model_completed.attributes["step_number"] == 1
    assert model_completed.attributes["tool_call_count"] == 0
    assert model_completed.provider == "test-provider"
    assert model_completed.model == "test-model"


@pytest.mark.asyncio
async def test_recorder_failure_does_not_interrupt_execution() -> None:
    class FailingRecorder:
        async def record(self, event: RuntimeEvent) -> None:
            raise RuntimeError("Recorder unavailable")

    adapter = FakeModelAdapter(response=make_response())

    registry = ModelRegistry()
    registry.register(adapter)

    executor = AgentExecutor(
        model_registry=registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        event_recorder=FailingRecorder(),
    )

    result = await executor.execute(
        make_config(),
        [Message(role=MessageRole.USER, content="Hello")],
    )

    assert isinstance(result, AgentRunResult)
    assert result.model_step_count == 1
    assert result.final_response.message is not None
    assert result.final_response.message.content[0].text == "Hello!"
