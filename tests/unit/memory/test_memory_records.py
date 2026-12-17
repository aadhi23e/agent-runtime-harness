"""Tests for Memory data records."""

from datetime import UTC, datetime, timedelta

import pytest

from agent_runtime.memory import MemoryQuery, MemoryRecord, SessionRecord


def test_session_record_uses_utc_timestamps() -> None:
    session = SessionRecord(id="session-1")

    assert session.created_at.tzinfo is UTC
    assert session.updated_at.tzinfo is UTC


def test_session_record_normalizes_metadata() -> None:
    session = SessionRecord(
        id="session-1",
        metadata={"source": "test"},
    )

    assert session.metadata == {"source": "test"}


def test_session_record_rejects_empty_id() -> None:
    with pytest.raises(ValueError, match="session id"):
        SessionRecord(id=" ")


def test_session_record_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        SessionRecord(
            id="session-1",
            created_at=datetime(2026, 1, 1),
        )


def test_session_record_rejects_invalid_timestamp_order() -> None:
    now = datetime.now(UTC)

    with pytest.raises(ValueError, match="earlier"):
        SessionRecord(
            id="session-1",
            created_at=now,
            updated_at=now - timedelta(seconds=1),
        )


def test_session_record_rejects_invalid_metadata() -> None:
    with pytest.raises(ValueError, match="metadata keys"):
        SessionRecord(id="session-1", metadata={" ": "value"})


def test_memory_record_normalizes_tags_and_metadata() -> None:
    memory = MemoryRecord(
        id="memory-1",
        content="User prefers concise technical explanations.",
        user_id="user-1",
        tags=["preference", "communication"],
        metadata={"source": "conversation"},
    )

    assert memory.tags == ("preference", "communication")
    assert memory.metadata == {"source": "conversation"}


def test_memory_record_rejects_empty_content() -> None:
    with pytest.raises(ValueError, match="memory content"):
        MemoryRecord(id="memory-1", content=" ")


def test_memory_record_rejects_string_as_tags() -> None:
    with pytest.raises(TypeError, match="sequence of strings"):
        MemoryRecord(
            id="memory-1",
            content="Some memory",
            tags="invalid",
        )


def test_memory_record_rejects_invalid_tag() -> None:
    with pytest.raises(ValueError, match="non-empty strings"):
        MemoryRecord(
            id="memory-1",
            content="Some memory",
            tags=("valid", " "),
        )


def test_memory_query_defaults() -> None:
    query = MemoryQuery()

    assert query.user_id is None
    assert query.session_id is None
    assert query.tags == ()
    assert query.limit == 20


def test_memory_query_normalizes_tags() -> None:
    query = MemoryQuery(tags=["preference", "project"])

    assert query.tags == ("preference", "project")


@pytest.mark.parametrize("limit", [0, -1])
def test_memory_query_rejects_non_positive_limit(limit: int) -> None:
    with pytest.raises(ValueError, match="limit must be positive"):
        MemoryQuery(limit=limit)


def test_memory_query_rejects_boolean_limit() -> None:
    with pytest.raises(TypeError, match="limit must be an integer"):
        MemoryQuery(limit=True)
