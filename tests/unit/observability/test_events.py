"""Tests for structured runtime events."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone

import pytest

from agent_runtime.observability import (
    EventType,
    RuntimeEvent,
    new_run_id,
    new_step_id,
)


def test_create_generates_event_id_and_utc_timestamp() -> None:
    event = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    assert str(event.event_id).startswith("evt_")
    assert event.event_type is EventType.RUN_STARTED
    assert event.timestamp.tzinfo is UTC


def test_create_preserves_event_context() -> None:
    run_id = new_run_id()
    step_id = new_step_id()

    event = RuntimeEvent.create(
        EventType.MODEL_CALL_COMPLETED,
        run_id,
        step_id=step_id,
        provider="ollama",
        model="llama3.2:3b",
        attributes={"duration_ms": 125.5, "input_tokens": 42},
    )

    assert event.run_id == run_id
    assert event.step_id == step_id
    assert event.provider == "ollama"
    assert event.model == "llama3.2:3b"
    assert event.attributes["duration_ms"] == 125.5
    assert event.attributes["input_tokens"] == 42


def test_event_timestamp_is_normalized_to_utc() -> None:
    non_utc_timestamp = datetime(
        2026,
        12,
        17,
        12,
        0,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    event = RuntimeEvent(
        event_id=RuntimeEvent.create(
            EventType.RUN_STARTED,
            new_run_id(),
        ).event_id,
        event_type=EventType.RUN_STARTED,
        run_id=new_run_id(),
        timestamp=non_utc_timestamp,
    )

    assert event.timestamp.tzinfo is UTC
    assert event.timestamp.hour == 6
    assert event.timestamp.minute == 30


def test_event_rejects_naive_timestamp() -> None:
    with pytest.raises(
        ValueError,
        match="timestamp must be timezone-aware",
    ):
        RuntimeEvent(
            event_id=RuntimeEvent.create(
                EventType.RUN_STARTED,
                new_run_id(),
            ).event_id,
            event_type=EventType.RUN_STARTED,
            run_id=new_run_id(),
            timestamp=datetime(2026, 12, 17, 12, 0),
        )


def test_event_attributes_are_immutable() -> None:
    attributes = {"duration_ms": 100.0}

    event = RuntimeEvent.create(
        EventType.MODEL_CALL_COMPLETED,
        new_run_id(),
        attributes=attributes,
    )

    attributes["duration_ms"] = 200.0

    assert event.attributes["duration_ms"] == 100.0

    with pytest.raises(TypeError):
        event.attributes["duration_ms"] = 300.0  # type: ignore[index]


def test_event_fields_are_immutable() -> None:
    event = RuntimeEvent.create(
        EventType.RUN_STARTED,
        new_run_id(),
    )

    with pytest.raises(FrozenInstanceError):
        event.event_type = EventType.RUN_COMPLETED  # type: ignore[misc]
