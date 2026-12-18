"""Tests for workflow contracts."""

from collections.abc import Mapping

import pytest

from agent_runtime.security.contracts import SecurityContext
from agent_runtime.workflows.contracts import (
    Workflow,
    WorkflowContext,
    WorkflowLimits,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
)


async def action(_: WorkflowContext) -> str:
    return "completed"


def test_workflow_limits_defaults() -> None:
    limits = WorkflowLimits()

    assert limits.max_steps == 32
    assert limits.timeout_seconds == 300.0
    assert limits.step_timeout_seconds == 60.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"max_steps": 0}, "max_steps"),
        ({"timeout_seconds": 0}, "timeout_seconds"),
        ({"step_timeout_seconds": 0}, "step_timeout_seconds"),
        ({"max_steps": -1}, "max_steps"),
        ({"timeout_seconds": -1}, "timeout_seconds"),
    ],
)
def test_workflow_limits_reject_invalid_values(
    kwargs: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        WorkflowLimits(**kwargs)


def test_workflow_step_rejects_empty_id() -> None:
    with pytest.raises(ValueError, match="step_id"):
        WorkflowStep(step_id=" ", action=action)


def test_workflow_step_rejects_non_callable_action() -> None:
    with pytest.raises(TypeError, match="callable"):
        WorkflowStep(step_id="step", action=None)  # type: ignore[arg-type]


def test_workflow_step_rejects_invalid_timeout() -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        WorkflowStep(
            step_id="step",
            action=action,
            timeout_seconds=0,
        )


def test_workflow_rejects_empty_name() -> None:
    with pytest.raises(ValueError, match="name"):
        Workflow(name=" ", steps=(WorkflowStep("step", action),))


def test_workflow_rejects_empty_steps() -> None:
    with pytest.raises(ValueError, match="at least one step"):
        Workflow(name="empty", steps=())


def test_workflow_rejects_duplicate_step_ids() -> None:
    step = WorkflowStep("duplicate", action)

    with pytest.raises(ValueError, match="unique"):
        Workflow(name="duplicate", steps=(step, step))


def test_workflow_rejects_excessive_steps() -> None:
    limits = WorkflowLimits(max_steps=1)
    steps = (
        WorkflowStep("first", action),
        WorkflowStep("second", action),
    )

    with pytest.raises(ValueError, match="limit"):
        Workflow(name="limited", steps=steps, limits=limits)


def test_workflow_context_reads_and_writes_state() -> None:
    context = WorkflowContext(
        workflow_id="workflow-1",
        workflow_name="test",
        inputs={"topic": "agents"},
    )

    assert context.get("missing") is None
    assert context.get("missing", "default") == "default"

    context.set("result", "completed")

    assert context.get("result") == "completed"


def test_workflow_context_rejects_empty_state_key() -> None:
    context = WorkflowContext(
        workflow_id="workflow-1",
        workflow_name="test",
        inputs={},
    )

    with pytest.raises(ValueError, match="State key"):
        context.set(" ", "value")


def test_workflow_context_accepts_security_context() -> None:
    security_context = SecurityContext(principal_id="user-1")

    context = WorkflowContext(
        workflow_id="workflow-1",
        workflow_name="test",
        inputs={},
        security_context=security_context,
    )

    assert context.security_context is security_context


def test_workflow_result_counts_step_statuses() -> None:
    from agent_runtime.workflows.contracts import (
        WorkflowResult,
        WorkflowStepResult,
    )

    result = WorkflowResult(
        workflow_id="workflow-1",
        workflow_name="test",
        status=WorkflowStatus.FAILED,
        steps=(
            WorkflowStepResult("one", WorkflowStepStatus.COMPLETED),
            WorkflowStepResult("two", WorkflowStepStatus.FAILED),
            WorkflowStepResult("three", WorkflowStepStatus.SKIPPED),
        ),
        outputs={},
        duration_ms=10.0,
    )

    assert result.successful_steps == 1
    assert result.failed_steps == 1
    assert result.skipped_steps == 1


def test_workflow_context_inputs_are_mapping() -> None:
    context = WorkflowContext(
        workflow_id="workflow-1",
        workflow_name="test",
        inputs={"topic": "agents"},
    )

    assert isinstance(context.inputs, Mapping)
