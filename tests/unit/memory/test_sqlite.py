"""Tests for SQLite session and long-term memory persistence."""

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from agent_runtime.context import (
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.memory.errors import (
    MemorySerializationError,
    SessionNotFoundError,
)
from agent_runtime.memory.records import (
    MemoryQuery,
    MemoryRecord,
    SessionRecord,
)
from agent_runtime.memory.sqlite import SQLiteMemoryStore


async def create_store(tmp_path, filename: str = "memory.db") -> SQLiteMemoryStore:
    """Create and initialize a file-backed SQLite store."""

    store = SQLiteMemoryStore(tmp_path / filename)
    await store.initialize()
    return store


def make_session(
    session_id: str = "session-1",
    *,
    user_id: str = "user-1",
) -> SessionRecord:
    return SessionRecord(
        id=session_id,
        user_id=user_id,
        metadata={"source": "test"},
    )


def make_memory(
    memory_id: str,
    *,
    content: str = "User prefers concise explanations.",
    user_id: str | None = "user-1",
    session_id: str | None = "session-1",
    tags: tuple[str, ...] = ("preference",),
    updated_at: datetime | None = None,
) -> MemoryRecord:
    now = datetime.now(UTC)

    return MemoryRecord(
        id=memory_id,
        content=content,
        user_id=user_id,
        session_id=session_id,
        tags=tags,
        created_at=now,
        updated_at=updated_at or now,
        metadata={"source": "test"},
    )


@pytest.mark.asyncio
async def test_initialize_creates_database_and_tables(tmp_path) -> None:
    database_path = tmp_path / "memory.db"
    store = SQLiteMemoryStore(database_path)

    await store.initialize()

    assert database_path.exists()

    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            """
        ).fetchall()

    table_names = {row[0] for row in rows}

    assert {"sessions", "messages", "memories"}.issubset(table_names)


@pytest.mark.asyncio
async def test_initialize_is_idempotent(tmp_path) -> None:
    store = await create_store(tmp_path)

    await store.initialize()
    await store.initialize()

    session = make_session()
    await store.create(session)

    assert await store.get_session(session.id) == session


@pytest.mark.asyncio
async def test_store_requires_initialization(tmp_path) -> None:
    store = SQLiteMemoryStore(tmp_path / "memory.db")

    with pytest.raises(Exception, match="must be initialized"):
        await store.create(make_session())


def test_store_rejects_in_memory_database() -> None:
    with pytest.raises(ValueError, match="file-backed"):
        SQLiteMemoryStore(":memory:")


@pytest.mark.asyncio
async def test_session_create_and_retrieve(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    created = await store.create(session)
    retrieved = await store.get_session(session.id)

    assert created == session
    assert retrieved == session


@pytest.mark.asyncio
async def test_session_retrieve_returns_none_for_missing_id(tmp_path) -> None:
    store = await create_store(tmp_path)

    assert await store.get_session("missing-session") is None


@pytest.mark.asyncio
async def test_session_update(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)

    updated = SessionRecord(
        id=session.id,
        user_id="user-2",
        created_at=session.created_at,
        updated_at=session.updated_at + timedelta(minutes=1),
        metadata={"source": "updated"},
    )

    result = await store.update(updated)

    assert result == updated
    assert await store.get_session(session.id) == updated


@pytest.mark.asyncio
async def test_session_update_raises_for_missing_session(tmp_path) -> None:
    store = await create_store(tmp_path)

    with pytest.raises(SessionNotFoundError):
        await store.update(make_session("missing-session"))


@pytest.mark.asyncio
async def test_session_delete(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)

    assert await store.delete_session(session.id) is True
    assert await store.get_session(session.id) is None


@pytest.mark.asyncio
async def test_session_delete_returns_false_for_missing_session(tmp_path) -> None:
    store = await create_store(tmp_path)

    assert await store.delete_session("missing-session") is False


@pytest.mark.asyncio
async def test_append_and_list_messages(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)

    messages = (
        Message(role=MessageRole.USER, content="Hello"),
        Message(role=MessageRole.ASSISTANT, content="Hello there."),
    )

    for message in messages:
        await store.append_message(session.id, message)

    result = await store.list_messages(session.id)

    assert result == messages


@pytest.mark.asyncio
async def test_message_content_parts_round_trip(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)

    message = Message(
        role=MessageRole.USER,
        content=(
            TextContent(text="Describe this image.", source="user"),
            ImageContent(uri="file:///tmp/image.png", detail="high"),
            FileContent(
                uri="file:///tmp/document.pdf",
                mime_type="application/pdf",
                filename="document.pdf",
            ),
        ),
    )

    await store.append_message(session.id, message)

    result = await store.list_messages(session.id)

    assert len(result) == 1
    assert result[0] == message
    assert result[0].content == message.content


@pytest.mark.asyncio
async def test_tool_call_history_round_trip(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)

    tool_calls = (
        {
            "id": "call-1",
            "name": "calculator",
            "arguments": {"expression": "2 + 2"},
        },
    )

    message = Message(
        role=MessageRole.ASSISTANT,
        content="I will calculate that.",
        tool_calls=tool_calls,
    )

    await store.append_message(session.id, message)

    result = await store.list_messages(session.id)

    assert len(result) == 1
    assert result[0].tool_calls == tool_calls
    assert result[0] == message


@pytest.mark.asyncio
async def test_append_message_raises_for_missing_session(tmp_path) -> None:
    store = await create_store(tmp_path)

    message = Message(
        role=MessageRole.USER,
        content="Hello",
    )

    with pytest.raises(SessionNotFoundError):
        await store.append_message("missing-session", message)


@pytest.mark.asyncio
async def test_list_messages_raises_for_missing_session(tmp_path) -> None:
    store = await create_store(tmp_path)

    with pytest.raises(SessionNotFoundError):
        await store.list_messages("missing-session")


@pytest.mark.asyncio
async def test_deleting_session_cascades_to_messages(tmp_path) -> None:
    store = await create_store(tmp_path)
    session = make_session()

    await store.create(session)
    await store.append_message(
        session.id,
        Message(role=MessageRole.USER, content="Hello"),
    )

    assert len(await store.list_messages(session.id)) == 1

    assert await store.delete_session(session.id) is True
    assert await store.get_session(session.id) is None

    with sqlite3.connect(tmp_path / "memory.db") as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ?",
            (session.id,),
        ).fetchone()[0]

    assert count == 0


@pytest.mark.asyncio
async def test_memory_save_and_retrieve(tmp_path) -> None:
    store = await create_store(tmp_path)
    memory = make_memory("memory-1")

    saved = await store.save(memory)
    retrieved = await store.get_memory(memory.id)

    assert saved == memory
    assert retrieved == memory


@pytest.mark.asyncio
async def test_memory_save_updates_existing_record(tmp_path) -> None:
    store = await create_store(tmp_path)
    original = make_memory("memory-1")

    await store.save(original)

    updated = MemoryRecord(
        id=original.id,
        content="User prefers detailed technical explanations.",
        user_id=original.user_id,
        session_id=original.session_id,
        tags=("preference", "communication"),
        created_at=original.created_at,
        updated_at=original.updated_at + timedelta(minutes=1),
        metadata={"source": "updated"},
    )

    await store.save(updated)

    assert await store.get_memory(original.id) == updated


@pytest.mark.asyncio
async def test_memory_retrieve_returns_none_for_missing_id(tmp_path) -> None:
    store = await create_store(tmp_path)

    assert await store.get_memory("missing-memory") is None


@pytest.mark.asyncio
async def test_memory_delete(tmp_path) -> None:
    store = await create_store(tmp_path)
    memory = make_memory("memory-1")

    await store.save(memory)

    assert await store.delete_memory(memory.id) is True
    assert await store.get_memory(memory.id) is None


@pytest.mark.asyncio
async def test_memory_delete_returns_false_for_missing_id(tmp_path) -> None:
    store = await create_store(tmp_path)

    assert await store.delete_memory("missing-memory") is False


@pytest.mark.asyncio
async def test_memory_search_filters_by_user(tmp_path) -> None:
    store = await create_store(tmp_path)

    await store.save(make_memory("memory-1", user_id="user-1"))
    await store.save(make_memory("memory-2", user_id="user-2"))

    results = await store.search(MemoryQuery(user_id="user-1"))

    assert [record.id for record in results] == ["memory-1"]


@pytest.mark.asyncio
async def test_memory_search_filters_by_session(tmp_path) -> None:
    store = await create_store(tmp_path)

    await store.save(make_memory("memory-1", session_id="session-1"))
    await store.save(make_memory("memory-2", session_id="session-2"))

    results = await store.search(MemoryQuery(session_id="session-1"))

    assert [record.id for record in results] == ["memory-1"]


@pytest.mark.asyncio
async def test_memory_search_filters_by_tags(tmp_path) -> None:
    store = await create_store(tmp_path)

    await store.save(
        make_memory(
            "memory-1",
            tags=("preference", "communication"),
        )
    )
    await store.save(
        make_memory(
            "memory-2",
            tags=("preference",),
        )
    )

    results = await store.search(MemoryQuery(tags=("preference", "communication")))

    assert [record.id for record in results] == ["memory-1"]


@pytest.mark.asyncio
async def test_memory_search_applies_limit(tmp_path) -> None:
    store = await create_store(tmp_path)
    base_time = datetime(2026, 1, 1, tzinfo=UTC)

    for index in range(3):
        timestamp = base_time + timedelta(minutes=index)

        await store.save(
            MemoryRecord(
                id=f"memory-{index}",
                content=f"Memory {index}",
                created_at=timestamp,
                updated_at=timestamp,
            )
        )

    results = await store.search(MemoryQuery(limit=2))

    assert len(results) == 2
    assert [record.id for record in results] == ["memory-2", "memory-1"]


@pytest.mark.asyncio
async def test_memory_search_combines_filters(tmp_path) -> None:
    store = await create_store(tmp_path)

    await store.save(
        make_memory(
            "memory-1",
            user_id="user-1",
            session_id="session-1",
            tags=("preference", "project"),
        )
    )
    await store.save(
        make_memory(
            "memory-2",
            user_id="user-1",
            session_id="session-2",
            tags=("preference", "project"),
        )
    )
    await store.save(
        make_memory(
            "memory-3",
            user_id="user-1",
            session_id="session-1",
            tags=("preference",),
        )
    )

    results = await store.search(
        MemoryQuery(
            user_id="user-1",
            session_id="session-1",
            tags=("preference", "project"),
        )
    )

    assert [record.id for record in results] == ["memory-1"]


@pytest.mark.asyncio
async def test_data_survives_new_store_instance(tmp_path) -> None:
    first_store = await create_store(tmp_path)
    session = make_session()
    memory = make_memory("memory-1")

    await first_store.create(session)
    await first_store.append_message(
        session.id,
        Message(role=MessageRole.USER, content="Persist this message."),
    )
    await first_store.save(memory)

    second_store = SQLiteMemoryStore(tmp_path / "memory.db")
    await second_store.initialize()

    persisted_session = await second_store.get_session(session.id)

    assert persisted_session is not None
    assert persisted_session.id == session.id
    assert persisted_session.user_id == session.user_id
    assert persisted_session.created_at == session.created_at
    assert persisted_session.updated_at > session.updated_at
    assert persisted_session.metadata == session.metadata
    assert await second_store.get_memory(memory.id) == memory
    assert await second_store.list_messages(session.id) == (
        Message(role=MessageRole.USER, content="Persist this message."),
    )


@pytest.mark.asyncio
async def test_invalid_session_metadata_raises_serialization_error(
    tmp_path,
) -> None:
    store = await create_store(tmp_path)

    session = SessionRecord(
        id="session-invalid",
        metadata={"unsupported": object()},
    )

    with pytest.raises(MemorySerializationError):
        await store.create(session)


@pytest.mark.asyncio
async def test_invalid_memory_metadata_raises_serialization_error(
    tmp_path,
) -> None:
    store = await create_store(tmp_path)

    memory = MemoryRecord(
        id="memory-invalid",
        content="This record cannot be serialized.",
        metadata={"unsupported": object()},
    )

    with pytest.raises(MemorySerializationError):
        await store.save(memory)


# @pytest.mark.asyncio
# async def test_invalid_message_tool_calls_raise_serialization_error(
#     tmp_path,
# ) -> None:
#     store = await create_store(tmp_path)
#     session = make_session()

#     await store.create(session)

#     message = Message(
#         role=MessageRole.ASSISTANT,
#         content="Calling a tool.",
#         tool_calls=(
#             {
#                 "id": "call-1",
#                 "type": "function",
#                 "function": {
#                     "name": "example",
#                     "arguments": object(),
#                 },
#             },
#         ),
#     )

#     with pytest.raises(MemorySerializationError):
#         await store.append_message(session.id, message)
