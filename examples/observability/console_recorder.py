"""Send observability events to Python's logging system."""

import asyncio
import logging

from agent_runtime.observability import (
    ConsoleEventRecorder,
    EventType,
    RuntimeEvent,
    new_run_id,
)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    recorder = ConsoleEventRecorder()
    run_id = new_run_id()

    await recorder.record(
        RuntimeEvent.create(
            EventType.RUN_STARTED,
            run_id,
            attributes={"source": "console-recorder-example"},
        )
    )

    await recorder.record(
        RuntimeEvent.create(
            EventType.RUN_COMPLETED,
            run_id,
            attributes={"duration_ms": 12.5},
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
