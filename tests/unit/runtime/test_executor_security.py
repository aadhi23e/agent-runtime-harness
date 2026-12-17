"""Tests for security context propagation through the agent runtime."""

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
    ToolDefinition,
)
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest, ToolCall
from agent_runtime.models.streaming import ModelStreamEvent
from agent_runtime.observability import InMemoryEventRecorder
from agent_runtime.runtime import AgentExecutor, AgentRunConfig
from agent_runtime.security import (
    PermissionDecision,
    PermissionEffect,
    SecurityContext,
)
from agent_runtime.tools import ToolExecutor, ToolRegistry


class SequenceModelAdapter:
    """Fake adapter that returns a sequence of responses."""

    provider = "test-provider"

    def __init__(self, responses: list[ModelResponse]) -> None:
        self.responses = responses
        self.requests: list[ModelRequest] = []

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.requests.append(request)

        if not self.responses:
            raise RuntimeError("No fake responses remaining")

        return self.responses.pop(0)

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        raise NotImplementedError

    def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        raise NotImplementedError


class StubPermissionPolicy:
    """Capture permission requests and return a configured decision."""

    def __init__(self, decision: PermissionDecision) -> None:
        self.decision = decision
        self.requests = []

    async def evaluate(self, request):
        self.requests.append(request)
        return self.decision


def make_final_response() -> ModelResponse:
    return ModelResponse(
        provider="test-provider",
        model="test-model",
        message=Message(
            role=MessageRole.ASSISTANT,
            content="The tool call was handled.",
        ),
        finish_reason=FinishReason.STOP,
    )


def make_tool_response() -> ModelResponse:
    return ModelResponse(
        provider="test-provider",
        model="test-model",
        message=None,
        finish_reason=FinishReason.TOOL_CALLS,
        tool_calls=(
            ToolCall(
                id="call-security-001",
                name="lookup",
                arguments={"query": "security"},
            ),
        ),
    )


def make_runtime(
    adapter: SequenceModelAdapter,
    tool_registry: ToolRegistry,
    tool_executor: ToolExecutor,
    recorder: InMemoryEventRecorder | None = None,
) -> AgentExecutor:
    model_registry = ModelRegistry()
    model_registry.register(adapter)

    return AgentExecutor(
        model_registry=model_registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        tool_registry=tool_registry,
        tool_executor=tool_executor,
        event_recorder=recorder,
    )


def make_tool_registry(function: object) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name="lookup",
            description="Look up information.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        ),
        function,
    )
    return registry


@pytest.mark.asyncio
async def test_runtime_propagates_principal_and_generated_run_id() -> None:
    policy = StubPermissionPolicy(PermissionDecision(effect=PermissionEffect.ALLOW))

    tool_registry = make_tool_registry(lambda query: f"Result: {query}")
    tool_executor = ToolExecutor(
        tool_registry,
        permission_policy=policy,
    )

    adapter = SequenceModelAdapter([make_tool_response(), make_final_response()])
    executor = make_runtime(adapter, tool_registry, tool_executor)

    caller_context = SecurityContext(
        principal_id="user-123",
        run_id="caller-supplied-run-id",
    )

    result = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
            max_steps=3,
        ),
        [Message(role=MessageRole.USER, content="Look this up.")],
        security_context=caller_context,
    )

    assert result.tool_calls_executed == 1
    assert result.successful_tool_calls == 1
    assert len(policy.requests) == 1

    permission_request = policy.requests[0]

    assert permission_request.principal_id == "user-123"
    assert permission_request.run_id is not None
    assert permission_request.run_id != "caller-supplied-run-id"


@pytest.mark.asyncio
async def test_runtime_uses_same_run_id_as_observability_events() -> None:
    policy = StubPermissionPolicy(PermissionDecision(effect=PermissionEffect.ALLOW))

    tool_registry = make_tool_registry(lambda query: f"Result: {query}")
    tool_executor = ToolExecutor(
        tool_registry,
        permission_policy=policy,
    )

    adapter = SequenceModelAdapter([make_tool_response(), make_final_response()])
    recorder = InMemoryEventRecorder()

    executor = make_runtime(
        adapter,
        tool_registry,
        tool_executor,
        recorder,
    )

    await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
            max_steps=3,
        ),
        [Message(role=MessageRole.USER, content="Look this up.")],
        security_context=SecurityContext(principal_id="user-456"),
    )

    assert len(policy.requests) == 1

    policy_run_id = policy.requests[0].run_id
    event_run_ids = {event.run_id for event in recorder.events}

    assert policy_run_id is not None
    assert event_run_ids == {policy_run_id}


@pytest.mark.asyncio
async def test_denied_tool_returns_failure_and_runtime_continues() -> None:
    invoked = False

    def lookup(query: str) -> str:
        nonlocal invoked
        invoked = True
        return f"Result: {query}"

    policy = StubPermissionPolicy(
        PermissionDecision(
            effect=PermissionEffect.DENY,
            reason="Tool access denied.",
            policy_id="test-deny",
        )
    )

    tool_registry = make_tool_registry(lookup)
    tool_executor = ToolExecutor(
        tool_registry,
        permission_policy=policy,
    )

    adapter = SequenceModelAdapter([make_tool_response(), make_final_response()])
    executor = make_runtime(adapter, tool_registry, tool_executor)

    result = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
            max_steps=3,
        ),
        [Message(role=MessageRole.USER, content="Look this up.")],
    )

    assert invoked is False
    assert result.model_step_count == 2
    assert result.tool_calls_executed == 1
    assert result.successful_tool_calls == 0
    assert result.failed_tool_calls == 1

    failed_execution = result.steps[0].tool_executions[0]

    assert failed_execution.success is False
    assert failed_execution.error_type == "PermissionDeniedError"

    assert result.final_response.message is not None
    assert result.final_response.message.content[0].text == (
        "The tool call was handled."
    )

    follow_up_messages = adapter.requests[1].messages
    tool_result_message = follow_up_messages[-1]

    assert tool_result_message.role == MessageRole.TOOL
    assert tool_result_message.tool_call_id == "call-security-001"
    assert "PermissionDeniedError" in tool_result_message.content[0].text
