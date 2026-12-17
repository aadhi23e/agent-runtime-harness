"""Protocols for observability integrations."""

from typing import Protocol

from agent_runtime.observability.events import RuntimeEvent


class EventRecorder(Protocol):
    """Interface implemented by runtime event recorders."""

    async def record(self, event: RuntimeEvent) -> None:
        """Record a runtime event."""
        ...
