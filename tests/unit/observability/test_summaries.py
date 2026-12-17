"""Tests for runtime execution summaries."""

from agent_runtime.observability import (
    EventType,
    RunStatus,
    RuntimeEvent,
    build_run_summary,
    new_run_id,
    new_step_id,
)


def test_build_summary_for_successful_run() -> None:
    run_id = new_run_id()
    step_id = new_step_id()

    events = [
        RuntimeEvent.create(EventType.RUN_STARTED, run_id),
        RuntimeEvent.create(
            EventType.MODEL_CALL_STARTED,
            run_id,
            step_id=step_id,
        ),
        RuntimeEvent.create(
            EventType.MODEL_CALL_COMPLETED,
            run_id,
            step_id=step_id,
            attributes={
                "duration_ms": 120.5,
                "input_tokens": 100,
                "output_tokens": 40,
                "total_tokens": 140,
                "cost_usd": 0.002,
            },
        ),
        RuntimeEvent.create(
            EventType.TOOL_EXECUTION_COMPLETED,
            run_id,
            step_id=step_id,
            tool_call_id="call-1",
            attributes={
                "tool_name": "calculator",
                "duration_ms": 12.5,
                "success": True,
            },
        ),
        RuntimeEvent.create(
            EventType.RUN_COMPLETED,
            run_id,
            attributes={
                "duration_ms": 150.0,
                "model_step_count": 1,
                "tool_calls_executed": 1,
                "successful_tool_calls": 1,
                "failed_tool_calls": 0,
            },
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.run_id == run_id
    assert summary.status is RunStatus.COMPLETED
    assert summary.model_step_count == 1
    assert summary.tool_calls_executed == 1
    assert summary.successful_tool_calls == 1
    assert summary.failed_tool_calls == 0
    assert summary.duration_ms == 150.0
    assert summary.model_duration_ms == 120.5
    assert summary.tool_duration_ms == 12.5
    assert summary.input_tokens == 100
    assert summary.output_tokens == 40
    assert summary.total_tokens == 140
    assert summary.cost_usd == 0.002


def test_build_summary_for_failed_run() -> None:
    run_id = new_run_id()

    events = [
        RuntimeEvent.create(EventType.RUN_STARTED, run_id),
        RuntimeEvent.create(
            EventType.RUN_FAILED,
            run_id,
            attributes={
                "duration_ms": 75.0,
                "error_type": "AgentModelExecutionError",
            },
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.status is RunStatus.FAILED
    assert summary.duration_ms == 75.0
    assert summary.model_step_count == 0
    assert summary.tool_calls_executed == 0
    assert summary.model_duration_ms is None
    assert summary.tool_duration_ms is None


def test_build_summary_for_incomplete_run() -> None:
    run_id = new_run_id()

    events = [
        RuntimeEvent.create(EventType.RUN_STARTED, run_id),
        RuntimeEvent.create(
            EventType.MODEL_CALL_STARTED,
            run_id,
            step_id=new_step_id(),
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.status is RunStatus.UNKNOWN
    assert summary.model_step_count == 1
    assert summary.duration_ms is None
    assert summary.model_duration_ms is None


def test_build_summary_ignores_other_runs() -> None:
    run_id = new_run_id()
    other_run_id = new_run_id()

    events = [
        RuntimeEvent.create(EventType.RUN_STARTED, run_id),
        RuntimeEvent.create(
            EventType.MODEL_CALL_STARTED,
            other_run_id,
            step_id=new_step_id(),
        ),
        RuntimeEvent.create(
            EventType.RUN_COMPLETED,
            run_id,
            attributes={"duration_ms": 10.0},
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.model_step_count == 0
    assert summary.status is RunStatus.COMPLETED


def test_summary_does_not_report_partial_token_totals() -> None:
    run_id = new_run_id()

    events = [
        RuntimeEvent.create(
            EventType.MODEL_CALL_COMPLETED,
            run_id,
            step_id=new_step_id(),
            attributes={
                "duration_ms": 100.0,
                "input_tokens": 50,
                "output_tokens": 20,
                "total_tokens": 70,
            },
        ),
        RuntimeEvent.create(
            EventType.MODEL_CALL_COMPLETED,
            run_id,
            step_id=new_step_id(),
            attributes={"duration_ms": 90.0},
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.model_duration_ms == 190.0
    assert summary.input_tokens is None
    assert summary.output_tokens is None
    assert summary.total_tokens is None
    assert summary.cost_usd is None


def test_summary_reports_failed_tool_execution() -> None:
    run_id = new_run_id()

    events = [
        RuntimeEvent.create(
            EventType.TOOL_EXECUTION_COMPLETED,
            run_id,
            tool_call_id="call-failed",
            attributes={
                "tool_name": "calculator",
                "duration_ms": 4.5,
                "success": False,
                "error_type": "ToolValidationError",
            },
        ),
    ]

    summary = build_run_summary(events, run_id)

    assert summary.tool_calls_executed == 1
    assert summary.successful_tool_calls == 0
    assert summary.failed_tool_calls == 1
    assert summary.tool_duration_ms == 4.5
