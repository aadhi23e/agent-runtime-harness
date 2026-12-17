"""Use observability directly without running an agent."""

from agent_runtime.observability import (
    EventType,
    InMemoryEventRecorder,
    RuntimeEvent,
    build_run_summary,
    new_run_id,
    new_step_id,
)


async def main() -> None:
    recorder = InMemoryEventRecorder()
    run_id = new_run_id()
    step_id = new_step_id()

    events = [
        RuntimeEvent.create(EventType.RUN_STARTED, run_id),
        RuntimeEvent.create(
            EventType.MODEL_CALL_STARTED,
            run_id,
            step_id=step_id,
            provider="example",
            model="example-model",
        ),
        RuntimeEvent.create(
            EventType.MODEL_CALL_COMPLETED,
            run_id,
            step_id=step_id,
            provider="example",
            model="example-model",
            attributes={
                "duration_ms": 420.5,
                "input_tokens": 120,
                "output_tokens": 35,
                "total_tokens": 155,
                "cost_usd": 0.001,
            },
        ),
        RuntimeEvent.create(
            EventType.RUN_COMPLETED,
            run_id,
            attributes={"duration_ms": 425.0},
        ),
    ]

    for event in events:
        await recorder.record(event)

    summary = build_run_summary(recorder.events, run_id)

    print("Recorded events:")
    for event in recorder.events:
        print(f"- {event.event_type.value}: {event.event_id}")

    print("\nRun summary:")
    print(f"Status: {summary.status.value}")
    print(f"Model steps: {summary.model_step_count}")
    print(f"Duration: {summary.duration_ms} ms")
    print(f"Input tokens: {summary.input_tokens}")
    print(f"Output tokens: {summary.output_tokens}")
    print(f"Cost: {summary.cost_usd}")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
