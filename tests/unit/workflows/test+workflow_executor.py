"""Tests for sequential workflow execution."""

import asyncio

import pytest

from agent_runtime.observability import EventType
from agent_runtime.security.contracts import SecurityContext
from agent_runtime.workflows.contracts import (
    Workflow,
    WorkflowContext,
    WorkflowLimits,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
)
from agent_runtime.workflows.errors import WorkflowExecutionError
from agent_runtime.workflows.executor import WorkflowExecutor


class RecordingEventRecorder:
    def __init__(self) -> None:
        self.events = []

    async def record(self, event: object) -> None:
        self.events.append(event)


class FailingEventRecorder:
    async def record(self, event: object) -> None:
        raise RuntimeError("Recorder unavailable")


@pytest.mark.asyncio
async def test_executes_steps_sequentially_and_shares_state() -> None:
    execution_order: list[str] = []

    async def first(context: WorkflowContext) -> str:
        execution_order.append("first")
        context.set("value", 42)
        return "first-output"

    async def second(context: WorkflowContext) -> str:
        execution_order.append("second")
        assert context.get("value") == 42
        return "second-output"

    workflow = Workflow(
        name="sequential",
        steps=(
            WorkflowStep("first", first),
            WorkflowStep("second", second),
        ),
    )

    result = await WorkflowExecutor().execute(workflow)

    assert execution_order == ["first", "second"]
    assert result.status is WorkflowStatus.COMPLETED
    assert result.successful_steps == 2
    assert result.failed_steps == 0
    assert result.skipped_steps == 0
    assert result.outputs["value"] == 42
    assert [step.output for step in result.steps] == [
        "first-output",
        "second-output",
    ]


@pytest.mark.asyncio
async def test_inputs_are_available_to_steps() -> None:
    async def action(context: WorkflowContext) -> str:
        return str(context.inputs["topic"])

    workflow = Workflow(
        name="inputs",
        steps=(WorkflowStep("read", action),),
    )

    result = await WorkflowExecutor().execute(
        workflow,
        {"topic": "agent engineering"},
    )

    assert result.steps[0].output == "agent engineering"


@pytest.mark.asyncio
async def test_inputs_are_copied_and_read_only() -> None:
    supplied = {"topic": "agents"}

    async def action(context: WorkflowContext) -> str:
        with pytest.raises(TypeError):
            context.inputs["topic"] = "changed"  # type: ignore[index]
        return str(context.inputs["topic"])

    workflow = Workflow(
        name="immutable-inputs",
        steps=(WorkflowStep("read", action),),
    )

    result = await WorkflowExecutor().execute(workflow, supplied)

    supplied["topic"] = "changed"

    assert result.steps[0].output == "agents"


@pytest.mark.asyncio
async def test_propagates_security_context() -> None:
    security_context = SecurityContext(principal_id="user-1")
    received: list[SecurityContext | None] = []

    async def action(context: WorkflowContext) -> None:
        received.append(context.security_context)

    workflow = Workflow(
        name="security",
        steps=(WorkflowStep("check", action),),
    )

    await WorkflowExecutor().execute(
        workflow,
        security_context=security_context,
    )

    assert received == [security_context]


@pytest.mark.asyncio
async def test_rejects_invalid_workflow_argument() -> None:
    with pytest.raises(TypeError, match="workflow"):
        await WorkflowExecutor().execute(None)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_rejects_invalid_inputs() -> None:
    workflow = Workflow(
        name="inputs",
        steps=(WorkflowStep("step", lambda _: asyncio.sleep(0)),),
    )

    with pytest.raises(TypeError, match="inputs"):
        await WorkflowExecutor().execute(workflow, [])  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_rejects_invalid_security_context() -> None:
    workflow = Workflow(
        name="security",
        steps=(WorkflowStep("step", lambda _: asyncio.sleep(0)),),
    )

    with pytest.raises(TypeError, match="security_context"):
        await WorkflowExecutor().execute(
            workflow,
            security_context="invalid",  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_stops_after_failure_and_skips_remaining_steps() -> None:
    async def fail(_: WorkflowContext) -> None:
        raise ValueError("invalid input")

    async def should_not_run(_: WorkflowContext) -> None:
        pytest.fail("Subsequent step should not execute")

    workflow = Workflow(
        name="stop-on-failure",
        steps=(
            WorkflowStep("first", fail),
            WorkflowStep("second", should_not_run),
        ),
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.steps[0].status is WorkflowStepStatus.FAILED
    assert result.steps[0].error_type == "ValueError"
    assert result.steps[1].status is WorkflowStepStatus.SKIPPED


@pytest.mark.asyncio
async def test_continues_after_failure_when_configured() -> None:
    async def fail(_: WorkflowContext) -> None:
        raise ValueError("expected")

    async def succeed(_: WorkflowContext) -> str:
        return "success"

    workflow = Workflow(
        name="continue-on-failure",
        steps=(
            WorkflowStep("first", fail),
            WorkflowStep("second", succeed),
        ),
        stop_on_failure=False,
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.failed_steps == 1
    assert result.successful_steps == 1
    assert result.skipped_steps == 0


@pytest.mark.asyncio
async def test_step_timeout_is_recorded() -> None:
    async def slow(_: WorkflowContext) -> None:
        await asyncio.sleep(1)

    workflow = Workflow(
        name="step-timeout",
        steps=(WorkflowStep("slow", slow, timeout_seconds=0.01),),
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.failed_steps == 1
    assert result.steps[0].error_type == "TimeoutError"


@pytest.mark.asyncio
async def test_step_timeout_continues_when_configured() -> None:
    async def slow(_: WorkflowContext) -> None:
        await asyncio.sleep(1)

    async def succeed(_: WorkflowContext) -> str:
        return "success"

    workflow = Workflow(
        name="step-timeout-continue",
        steps=(
            WorkflowStep("slow", slow, timeout_seconds=0.01),
            WorkflowStep("next", succeed),
        ),
        stop_on_failure=False,
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.failed_steps == 1
    assert result.successful_steps == 1


@pytest.mark.asyncio
async def test_workflow_timeout_marks_active_step_failed() -> None:
    async def slow(_: WorkflowContext) -> None:
        await asyncio.sleep(1)

    async def skipped(_: WorkflowContext) -> None:
        pytest.fail("Step should have been skipped")

    workflow = Workflow(
        name="workflow-timeout",
        steps=(
            WorkflowStep("slow", slow),
            WorkflowStep("skipped", skipped),
        ),
        limits=WorkflowLimits(timeout_seconds=0.02),
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.steps[0].step_id == "slow"
    assert result.steps[0].status is WorkflowStepStatus.FAILED
    assert result.steps[1].status is WorkflowStepStatus.SKIPPED


@pytest.mark.asyncio
async def test_cancellation_is_propagated() -> None:
    started = asyncio.Event()

    async def wait_for_cancellation(_: WorkflowContext) -> None:
        started.set()
        await asyncio.sleep(10)

    workflow = Workflow(
        name="cancel",
        steps=(WorkflowStep("wait", wait_for_cancellation),),
    )

    task = asyncio.create_task(WorkflowExecutor().execute(workflow))

    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_emits_workflow_lifecycle_events() -> None:
    recorder = RecordingEventRecorder()

    async def action(_: WorkflowContext) -> str:
        return "done"

    workflow = Workflow(
        name="events",
        steps=(WorkflowStep("step", action),),
    )

    result = await WorkflowExecutor(event_recorder=recorder).execute(workflow)

    event_types = [event.event_type for event in recorder.events]

    assert event_types == [
        EventType.WORKFLOW_STARTED,
        EventType.WORKFLOW_STEP_STARTED,
        EventType.WORKFLOW_STEP_COMPLETED,
        EventType.WORKFLOW_COMPLETED,
    ]
    assert result.status is WorkflowStatus.COMPLETED


@pytest.mark.asyncio
async def test_emits_failure_events() -> None:
    recorder = RecordingEventRecorder()

    async def fail(_: WorkflowContext) -> None:
        raise ValueError("failure")

    workflow = Workflow(
        name="failure-events",
        steps=(WorkflowStep("step", fail),),
    )

    await WorkflowExecutor(event_recorder=recorder).execute(workflow)

    event_types = [event.event_type for event in recorder.events]

    assert EventType.WORKFLOW_STEP_FAILED in event_types
    assert event_types[-1] is EventType.WORKFLOW_FAILED


@pytest.mark.asyncio
async def test_recorder_failure_does_not_break_execution() -> None:
    async def action(_: WorkflowContext) -> str:
        return "done"

    workflow = Workflow(
        name="recorder-failure",
        steps=(WorkflowStep("step", action),),
    )

    result = await WorkflowExecutor(
        event_recorder=FailingEventRecorder(),
    ).execute(workflow)

    assert result.status is WorkflowStatus.COMPLETED


@pytest.mark.asyncio
async def test_failed_step_raises_only_internally() -> None:
    async def fail(_: WorkflowContext) -> None:
        raise ValueError("failure")

    workflow = Workflow(
        name="failure",
        steps=(WorkflowStep("step", fail),),
    )

    result = await WorkflowExecutor().execute(workflow)

    assert result.status is WorkflowStatus.FAILED
    assert result.steps[0].error_message == "failure"
