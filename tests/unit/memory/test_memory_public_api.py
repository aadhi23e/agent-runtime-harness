"""Tests for the Memory public API."""

from agent_runtime.memory import (
    MemoryError,
    MemoryNotFoundError,
    MemoryPersistenceError,
    MemoryQuery,
    MemoryRecord,
    MemoryRecordError,
    MemorySerializationError,
    MemoryStore,
    SessionNotFoundError,
    SessionRecord,
    SessionStore,
)


def test_memory_public_api_exports() -> None:
    assert MemoryRecord is not None
    assert SessionRecord is not None
    assert MemoryQuery is not None
    assert MemoryStore is not None
    assert SessionStore is not None


def test_memory_exception_hierarchy() -> None:
    assert issubclass(MemoryNotFoundError, MemoryError)
    assert issubclass(SessionNotFoundError, MemoryError)
    assert issubclass(MemoryPersistenceError, MemoryError)
    assert issubclass(MemorySerializationError, MemoryPersistenceError)
    assert issubclass(MemoryRecordError, MemoryError)
