"""Typed identifiers used by runtime observability."""

from typing import NewType
from uuid import uuid4

RunID = NewType("RunID", str)
StepID = NewType("StepID", str)
EventID = NewType("EventID", str)


def new_run_id() -> RunID:
    """Generate a unique runtime run identifier."""
    return RunID(f"run_{uuid4().hex}")


def new_step_id() -> StepID:
    """Generate a unique runtime step identifier."""
    return StepID(f"step_{uuid4().hex}")


def new_event_id() -> EventID:
    """Generate a unique observability event identifier."""
    return EventID(f"evt_{uuid4().hex}")
