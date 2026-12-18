"""Structured event contracts for agent runtime observability."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from types import MappingProxyType

from agent_runtime.observability.identifiers import (
    EventID,
    RunID,
    StepID,
    new_event_id,
)


class EventType(StrEnum):
    """Lifecycle events emitted by the agent runtime."""

    RUN_STARTED = "run_started"
    MODEL_CALL_STARTED = "model_call_started"
    MODEL_CALL_COMPLETED = "model_call_completed"
    TOOL_EXECUTION_STARTED = "tool_execution_started"
    TOOL_EXECUTION_COMPLETED = "tool_execution_completed"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"

    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_STEP_STARTED = "workflow_step_started"
    WORKFLOW_STEP_COMPLETED = "workflow_step_completed"
    WORKFLOW_STEP_FAILED = "workflow_step_failed"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"

    AGENT_DELEGATION_STARTED = "agent_delegation_started"
    AGENT_TASK_STARTED = "agent_task_started"
    AGENT_TASK_COMPLETED = "agent_task_completed"
    AGENT_DELEGATION_COMPLETED = "agent_delegation_completed"
    AGENT_DELEGATION_FAILED = "agent_delegation_failed"


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    """Immutable structured event describing a runtime lifecycle occurrence.

    Attributes are intended for structured metadata, not preformatted log
    messages. The event does not prescribe how a recorder stores or exports it.
    """

    event_id: EventID
    event_type: EventType
    run_id: RunID
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    step_id: StepID | None = None
    tool_call_id: str | None = None
    provider: str | None = None
    model: str | None = None
    attributes: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Normalize timestamps and protect event attributes from mutation."""
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("RuntimeEvent timestamp must be timezone-aware.")

        object.__setattr__(
            self,
            "timestamp",
            self.timestamp.astimezone(UTC),
        )
        object.__setattr__(
            self,
            "attributes",
            MappingProxyType(dict(self.attributes)),
        )

    @classmethod
    def create(
        cls,
        event_type: EventType,
        run_id: RunID,
        *,
        step_id: StepID | None = None,
        tool_call_id: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        attributes: Mapping[str, object] | None = None,
    ) -> RuntimeEvent:
        """Create an event with a generated identifier and UTC timestamp."""
        return cls(
            event_id=new_event_id(),
            event_type=event_type,
            run_id=run_id,
            timestamp=datetime.now(UTC),
            step_id=step_id,
            tool_call_id=tool_call_id,
            provider=provider,
            model=model,
            attributes=attributes or {},
        )
