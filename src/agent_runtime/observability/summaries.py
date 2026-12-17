"""Runtime execution summary contracts and builders."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from agent_runtime.observability.events import EventType, RuntimeEvent
from agent_runtime.observability.identifiers import RunID

type NumericValue = int | float


class RunStatus(StrEnum):
    """Terminal status of an agent run."""

    COMPLETED = "completed"
    FAILED = "failed"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class RunSummary:
    """Aggregated metrics and outcome for one agent run."""

    run_id: RunID
    status: RunStatus
    model_step_count: int
    tool_calls_executed: int
    successful_tool_calls: int
    failed_tool_calls: int
    duration_ms: float | None
    model_duration_ms: float | None
    tool_duration_ms: float | None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    cost_usd: float | None = None


def _number_attribute(
    event: RuntimeEvent,
    name: str,
) -> NumericValue | None:
    value = event.attributes.get(name)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    return value


def _sum_attribute(
    events: Sequence[RuntimeEvent],
    name: str,
) -> NumericValue | None:
    """Sum a metric only when every relevant event supplies it."""
    if not events:
        return None

    values = [_number_attribute(event, name) for event in events]

    if any(value is None for value in values):
        return None

    return sum(value for value in values if value is not None)


def build_run_summary(
    events: Sequence[RuntimeEvent],
    run_id: RunID,
) -> RunSummary:
    """Build a summary for a run from its recorded lifecycle events.

    Events belonging to other runs are ignored. Missing optional measurements
    remain None. Token and cost totals are reported only when all completed
    model calls provide the corresponding measurement.
    """
    run_events = [event for event in events if event.run_id == run_id]

    model_started = [
        event
        for event in run_events
        if event.event_type is EventType.MODEL_CALL_STARTED
    ]
    model_completed = [
        event
        for event in run_events
        if event.event_type is EventType.MODEL_CALL_COMPLETED
    ]
    tool_completed = [
        event
        for event in run_events
        if event.event_type is EventType.TOOL_EXECUTION_COMPLETED
    ]

    completed_event = next(
        (
            event
            for event in reversed(run_events)
            if event.event_type is EventType.RUN_COMPLETED
        ),
        None,
    )
    failed_event = next(
        (
            event
            for event in reversed(run_events)
            if event.event_type is EventType.RUN_FAILED
        ),
        None,
    )

    if completed_event is not None:
        status = RunStatus.COMPLETED
        terminal_event = completed_event
    elif failed_event is not None:
        status = RunStatus.FAILED
        terminal_event = failed_event
    else:
        status = RunStatus.UNKNOWN
        terminal_event = None

    successful_tool_calls = sum(
        event.attributes.get("success") is True for event in tool_completed
    )
    failed_tool_calls = sum(
        event.attributes.get("success") is False for event in tool_completed
    )

    return RunSummary(
        run_id=run_id,
        status=status,
        model_step_count=len(model_started),
        tool_calls_executed=len(tool_completed),
        successful_tool_calls=successful_tool_calls,
        failed_tool_calls=failed_tool_calls,
        duration_ms=(
            _number_attribute(terminal_event, "duration_ms")
            if terminal_event is not None
            else None
        ),
        model_duration_ms=_sum_attribute(model_completed, "duration_ms"),
        tool_duration_ms=_sum_attribute(tool_completed, "duration_ms"),
        input_tokens=_sum_attribute(model_completed, "input_tokens"),
        output_tokens=_sum_attribute(model_completed, "output_tokens"),
        total_tokens=_sum_attribute(model_completed, "total_tokens"),
        cost_usd=_sum_attribute(model_completed, "cost_usd"),
    )
