"""Built-in event recorder implementations."""

import json
import logging
from typing import ClassVar

from agent_runtime.observability.events import RuntimeEvent


class NoOpEventRecorder:
    """Recorder that intentionally discards all events."""

    async def record(self, event: RuntimeEvent) -> None:
        """Discard an event."""
        del event


class InMemoryEventRecorder:
    """Recorder that retains events in memory."""

    def __init__(self) -> None:
        self._events: list[RuntimeEvent] = []

    async def record(self, event: RuntimeEvent) -> None:
        """Append an event to the in-memory collection."""
        self._events.append(event)

    @property
    def events(self) -> tuple[RuntimeEvent, ...]:
        """Return an immutable snapshot of recorded events."""
        return tuple(self._events)

    async def clear(self) -> None:
        """Remove all recorded events."""
        self._events.clear()


class ConsoleEventRecorder:
    """Recorder that emits structured JSON through Python logging."""

    DEFAULT_LOGGER_NAME: ClassVar[str] = "agent_runtime.observability"

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger(self.DEFAULT_LOGGER_NAME)

    async def record(self, event: RuntimeEvent) -> None:
        """Write an event as a structured JSON log entry."""
        payload = {
            "event_id": str(event.event_id),
            "event_type": event.event_type.value,
            "run_id": str(event.run_id),
            "step_id": str(event.step_id) if event.step_id is not None else None,
            "tool_call_id": event.tool_call_id,
            "timestamp": event.timestamp.isoformat(),
            "provider": event.provider,
            "model": event.model,
            "attributes": dict(event.attributes),
        }

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

        self._logger.info("%s", serialized)
