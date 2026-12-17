"""Tests for built-in observability event recorders."""

import json
import logging

import pytest

from agent_runtime.observability import (
    ConsoleEventRecorder,
    EventType,
    InMemoryEventRecorder,
    NoOpEventRecorder,
    RuntimeEvent,
    new_run_id,
    new_step_id,
)


@pytest.mark.asyncio
async def test_noop_recorder_discards_events() -> None:
    recorder = NoOpEventRecorder()
    event = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    result = await recorder.record(event)

    assert result is None


@pytest.mark.asyncio
async def test_in_memory_recorder_stores_events() -> None:
    recorder = InMemoryEventRecorder()
    first = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )
    second = RuntimeEvent.create(
        EventType.RUN_COMPLETED,
        new_run_id(),
    )

    await recorder.record(first)
    await recorder.record(second)

    assert recorder.events == (first, second)


@pytest.mark.asyncio
async def test_in_memory_recorder_returns_immutable_snapshot() -> None:
    recorder = InMemoryEventRecorder()
    first = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    await recorder.record(first)
    snapshot = recorder.events

    second = RuntimeEvent.create(
        EventType.RUN_COMPLETED,
        new_run_id(),
    )
    await recorder.record(second)

    assert snapshot == (first,)
    assert recorder.events == (first, second)


@pytest.mark.asyncio
async def test_in_memory_recorder_clear_removes_events() -> None:
    recorder = InMemoryEventRecorder()
    event = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    await recorder.record(event)
    await recorder.clear()

    assert recorder.events == ()


@pytest.mark.asyncio
async def test_console_recorder_emits_structured_json(
    caplog: pytest.LogCaptureFixture,
) -> None:
    logger = logging.getLogger("test.observability.console")
    recorder = ConsoleEventRecorder(logger=logger)

    event = RuntimeEvent.create(
        EventType.MODEL_CALL_COMPLETED,
        new_run_id(),
        step_id=new_step_id(),
        provider="ollama",
        model="llama3.2:3b",
        attributes={
            "duration_ms": 125.5,
            "input_tokens": 42,
            "output_tokens": 18,
        },
    )

    with caplog.at_level(logging.INFO, logger=logger.name):
        await recorder.record(event)

    assert len(caplog.records) == 1

    payload = json.loads(caplog.records[0].getMessage())

    assert payload["event_id"] == str(event.event_id)
    assert payload["event_type"] == "model_call_completed"
    assert payload["run_id"] == str(event.run_id)
    assert payload["step_id"] == str(event.step_id)
    assert payload["provider"] == "ollama"
    assert payload["model"] == "llama3.2:3b"
    assert payload["attributes"]["duration_ms"] == 125.5
    assert payload["attributes"]["input_tokens"] == 42
    assert payload["attributes"]["output_tokens"] == 18


@pytest.mark.asyncio
async def test_console_recorder_handles_missing_optional_fields(
    caplog: pytest.LogCaptureFixture,
) -> None:
    logger = logging.getLogger("test.observability.optional")
    recorder = ConsoleEventRecorder(logger=logger)

    event = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    with caplog.at_level(logging.INFO, logger=logger.name):
        await recorder.record(event)

    payload = json.loads(caplog.records[0].getMessage())

    assert payload["step_id"] is None
    assert payload["tool_call_id"] is None
    assert payload["provider"] is None
    assert payload["model"] is None
    assert payload["attributes"] == {}
