"""Tests for multi-agent task delegation."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from agent_runtime.context.messages import Message, MessageRole
from agent_runtime.multi_agent.contracts import AgentDefinition, AgentTask
from agent_runtime.multi_agent.coordinator import AgentCoordinator
from agent_runtime.multi_agent.errors import (
    AgentDelegationError,
    DelegationLimitExceededError,
)
from agent_runtime.multi_agent.registry import AgentRegistry
from agent_runtime.observability import EventType
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.executor import AgentExecutor
from agent_runtime.security.contracts import SecurityContext

from collections.abc import Sequence
from agent_runtime.context.messages import ContentPart
from agent_runtime.multi_agent.errors import AgentNotFoundError


class RecordingEventRecorder:
    def __init__(self) -> None:
        self.events = []

    async def record(self, event: object) -> None:
        self.events.append(event)


class FailingEventRecorder:
    async def record(self, event: object) -> None:
        raise RuntimeError("Recorder unavailable")


@pytest.fixture
def registry() -> AgentRegistry:
    result = AgentRegistry()

    executor = object.__new__(AgentExecutor)

    result.register(
        AgentDefinition(
            name="researcher",
            executor=executor,
            config=AgentRunConfig(
                model="test-model",
                provider="test-provider",
            ),
            description="Research agent",
        )
    )

    return result


def make_task(
    task_id: str = "task-1",
    agent_name: str = "researcher",
) -> AgentTask:
    return AgentTask(
        agent_name=agent_name,
        task_id=task_id,
        messages=[
            Message(
                role=MessageRole.USER,
                content="Research agent runtime architecture.",
            )
        ],
    )


def make_result(model: str = "test-model") -> SimpleNamespace:
    return SimpleNamespace(
        final_response=SimpleNamespace(model=model),
    )


@pytest.mark.asyncio
async def test_delegates_task_to_registered_agent(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())

    monkeypatch.setattr(AgentExecutor, "execute", execute)

    result = await AgentCoordinator(registry).delegate([make_task()])

    assert result.successful_tasks == 1
    assert result.tasks[0].task_id == "task-1"
    assert result.tasks[0].agent_name == "researcher"
    assert result.tasks[0].result.final_response.model == "test-model"
    execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_delegates_multiple_tasks_sequentially(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execution_order: list[str] = []

    async def execute(
        self: AgentExecutor,
        config: AgentRunConfig,
        messages: Sequence[Message],
        **kwargs: object,
    ) -> SimpleNamespace:
        execution_order.append(messages[0].content[0].text)
        return make_result()

    monkeypatch.setattr(AgentExecutor, "execute", execute)

    tasks = [
        make_task("task-1"),
        make_task("task-2"),
    ]

    result = await AgentCoordinator(registry).delegate(tasks)

    assert len(result.tasks) == 2
    assert result.successful_tasks == 2
    assert execution_order == [
        "Research agent runtime architecture.",
        "Research agent runtime architecture.",
    ]


@pytest.mark.asyncio
async def test_passes_task_instructions_to_agent(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    task = AgentTask(
        agent_name="researcher",
        task_id="task-1",
        messages=[Message(role=MessageRole.USER, content="Research this topic.")],
        system_instructions="Be precise.",
        developer_instructions="Return concise findings.",
    )

    await AgentCoordinator(registry).delegate([task])

    kwargs = execute.await_args.kwargs

    assert kwargs["system_instructions"] == "Be precise."
    assert kwargs["developer_instructions"] == "Return concise findings."


@pytest.mark.asyncio
async def test_propagates_security_context(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    security_context = SecurityContext(principal_id="user-1")

    await AgentCoordinator(registry).delegate(
        [make_task()],
        security_context=security_context,
    )

    assert execute.await_args.kwargs["security_context"] is security_context


@pytest.mark.asyncio
async def test_unknown_agent_raises_delegation_error(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    with pytest.raises(AgentDelegationError) as exc_info:
        await AgentCoordinator(registry).delegate([make_task(agent_name="unknown")])

    assert isinstance(exc_info.value.__cause__, AgentNotFoundError)
    execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_execution_failure_raises_delegation_error(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(side_effect=RuntimeError("model unavailable"))
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    with pytest.raises(AgentDelegationError) as exc_info:
        await AgentCoordinator(registry).delegate([make_task()])

    assert isinstance(exc_info.value.__cause__, RuntimeError)


@pytest.mark.asyncio
async def test_failure_records_completed_task_count(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(side_effect=[make_result(), RuntimeError("second task failed")])
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    recorder = RecordingEventRecorder()
    tasks = [
        make_task("task-1"),
        make_task("task-2"),
    ]

    with pytest.raises(AgentDelegationError):
        await AgentCoordinator(
            registry,
            event_recorder=recorder,
        ).delegate(tasks)

    failure_events = [
        event
        for event in recorder.events
        if event.event_type is EventType.AGENT_DELEGATION_FAILED
    ]

    assert len(failure_events) == 1
    assert failure_events[0].attributes["completed_tasks"] == 1


@pytest.mark.asyncio
async def test_rejects_empty_task_list(registry: AgentRegistry) -> None:
    with pytest.raises(ValueError, match="At least one task"):
        await AgentCoordinator(registry).delegate([])


@pytest.mark.asyncio
async def test_rejects_non_sequence_tasks(registry: AgentRegistry) -> None:
    with pytest.raises(TypeError, match="sequence"):
        await AgentCoordinator(registry).delegate("invalid")  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_rejects_invalid_task_entries(registry: AgentRegistry) -> None:
    with pytest.raises(TypeError, match="AgentTask"):
        await AgentCoordinator(registry).delegate(
            [None]  # type: ignore[list-item]
        )


@pytest.mark.asyncio
async def test_rejects_duplicate_task_ids(registry: AgentRegistry) -> None:
    with pytest.raises(ValueError, match="unique"):
        await AgentCoordinator(registry).delegate(
            [
                make_task("duplicate"),
                make_task("duplicate"),
            ]
        )


@pytest.mark.asyncio
async def test_enforces_delegation_limit(registry: AgentRegistry) -> None:
    coordinator = AgentCoordinator(registry, max_delegations=1)

    with pytest.raises(DelegationLimitExceededError):
        await coordinator.delegate(
            [
                make_task("task-1"),
                make_task("task-2"),
            ]
        )


def test_rejects_invalid_max_delegations(registry: AgentRegistry) -> None:
    with pytest.raises(ValueError, match="positive"):
        AgentCoordinator(registry, max_delegations=0)


def test_rejects_invalid_registry() -> None:
    with pytest.raises(TypeError, match="AgentRegistry"):
        AgentCoordinator(None)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_rejects_invalid_security_context(
    registry: AgentRegistry,
) -> None:
    with pytest.raises(TypeError, match="security_context"):
        await AgentCoordinator(registry).delegate(
            [make_task()],
            security_context="invalid",  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_emits_delegation_lifecycle_events(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    recorder = RecordingEventRecorder()

    await AgentCoordinator(
        registry,
        event_recorder=recorder,
    ).delegate([make_task()])

    event_types = [event.event_type for event in recorder.events]

    assert event_types == [
        EventType.AGENT_DELEGATION_STARTED,
        EventType.AGENT_TASK_STARTED,
        EventType.AGENT_TASK_COMPLETED,
        EventType.AGENT_DELEGATION_COMPLETED,
    ]


@pytest.mark.asyncio
async def test_delegation_events_use_agent_model_attribute(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result("model-x"))
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    recorder = RecordingEventRecorder()

    await AgentCoordinator(
        registry,
        event_recorder=recorder,
    ).delegate([make_task()])

    completed_event = next(
        event
        for event in recorder.events
        if event.event_type is EventType.AGENT_TASK_COMPLETED
    )

    assert completed_event.attributes["agent_model"] == "model-x"
    assert "agent_run_id" not in completed_event.attributes


@pytest.mark.asyncio
async def test_recorder_failure_does_not_break_delegation(
    registry: AgentRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = AsyncMock(return_value=make_result())
    monkeypatch.setattr(AgentExecutor, "execute", execute)

    result = await AgentCoordinator(
        registry,
        event_recorder=FailingEventRecorder(),
    ).delegate([make_task()])

    assert result.successful_tasks == 1
