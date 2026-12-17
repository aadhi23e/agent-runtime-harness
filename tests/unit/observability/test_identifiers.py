"""Tests for observability identifiers."""

from agent_runtime.observability import (
    new_event_id,
    new_run_id,
    new_step_id,
)


def test_run_ids_are_unique_and_prefixed() -> None:
    first = new_run_id()
    second = new_run_id()

    assert first != second
    assert str(first).startswith("run_")


def test_step_ids_are_unique_and_prefixed() -> None:
    first = new_step_id()
    second = new_step_id()

    assert first != second
    assert str(first).startswith("step_")


def test_event_ids_are_unique_and_prefixed() -> None:
    first = new_event_id()
    second = new_event_id()

    assert first != second
    assert str(first).startswith("evt_")
