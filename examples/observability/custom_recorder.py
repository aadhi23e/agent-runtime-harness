"""Implement an application-specific event recorder."""

import asyncio

from agent_runtime.observability import (
    EventRecorder,
    EventType,
    RuntimeEvent,
    new_run_id,
)


class ListEventRecorder:
    """A small application-owned recorder."""

    def __init__(self) -> None:
        self._events: list[RuntimeEvent] = []

    @property
    def events(self) -> tuple[RuntimeEvent, ...]:
        return tuple(self._events)

    async def record(self, event: RuntimeEvent) -> None:
        self._events.append(event)


async def main() -> None:
    recorder: EventRecorder = ListEventRecorder()
    run_id = new_run_id()

    await recorder.record(RuntimeEvent.create(EventType.RUN_STARTED, run_id))
    await recorder.record(
        RuntimeEvent.create(
            EventType.RUN_FAILED,
            run_id,
            attributes={
                "duration_ms": 18.2,
                "exception_type": "ExampleError",
                "exception_message": "Demonstration failure",
            },
        )
    )

    for event in recorder.events:
        print(event.event_type.value, dict(event.attributes))


if __name__ == "__main__":
    asyncio.run(main())
