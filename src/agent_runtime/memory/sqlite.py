"""SQLite persistence backend for sessions and long-term memory."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_runtime.context import (
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.context.content import ContentPart
from agent_runtime.memory.errors import (
    MemoryPersistenceError,
    MemorySerializationError,
    SessionNotFoundError,
)
from agent_runtime.memory.records import (
    MemoryQuery,
    MemoryRecord,
    SessionRecord,
)


class SQLiteMemoryStore:
    """SQLite implementation of SessionStore and MemoryStore.

    Each operation uses its own SQLite connection. The database must be
    initialized explicitly before other operations are performed.

    This implementation uses file-backed databases. Use a temporary
    directory or file for tests rather than an in-memory database.
    """

    def __init__(self, path: str | Path) -> None:
        if str(path) == ":memory:":
            raise ValueError("SQLiteMemoryStore requires a file-backed database.")

        self._path = Path(path)
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    async def initialize(self) -> None:
        """Create the database and its tables if they do not exist."""

        await asyncio.to_thread(self._initialize)

    def _initialize(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)

            with self._connect() as connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        user_id TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        metadata TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        name TEXT,
                        tool_call_id TEXT,
                        tool_calls TEXT NOT NULL,
                        FOREIGN KEY(session_id)
                            REFERENCES sessions(id)
                            ON DELETE CASCADE
                    );

                    CREATE INDEX IF NOT EXISTS idx_messages_session
                    ON messages(session_id, id);

                    CREATE TABLE IF NOT EXISTS memories (
                        id TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        user_id TEXT,
                        session_id TEXT,
                        tags TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        metadata TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_memories_user
                    ON memories(user_id);

                    CREATE INDEX IF NOT EXISTS idx_memories_session
                    ON memories(session_id);
                    """
                )

            self._initialized = True

        except sqlite3.Error as exc:
            raise MemoryPersistenceError(
                "Could not initialize the SQLite database."
            ) from exc

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            raise MemoryPersistenceError(
                "SQLiteMemoryStore must be initialized before use. "
                "Call await store.initialize()."
            )

    @staticmethod
    def _serialize(value: object) -> str:
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError(
                "Value cannot be serialized as JSON."
            ) from exc

    @staticmethod
    def _deserialize(value: str) -> Any:
        try:
            return json.loads(value)
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError("Stored JSON data is invalid.") from exc

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return value.isoformat()

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        try:
            timestamp = datetime.fromisoformat(value)
        except ValueError as exc:
            raise MemorySerializationError("Stored timestamp is invalid.") from exc

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise MemorySerializationError("Stored timestamp must be timezone-aware.")

        return timestamp

    @classmethod
    def _serialize_content(cls, message: Message) -> str:
        parts: list[dict[str, object]] = []

        for part in message.content:
            if isinstance(part, TextContent):
                parts.append(
                    {
                        "type": "text",
                        "text": part.text,
                        "source": part.source,
                    }
                )
            elif isinstance(part, ImageContent):
                parts.append(
                    {
                        "type": "image",
                        "uri": part.uri,
                        "detail": part.detail,
                    }
                )
            elif isinstance(part, FileContent):
                parts.append(
                    {
                        "type": "file",
                        "uri": part.uri,
                        "mime_type": part.mime_type,
                        "filename": part.filename,
                    }
                )
            else:
                raise MemorySerializationError(
                    "Message contains an unsupported content type."
                )

        return cls._serialize(parts)

    @classmethod
    def _deserialize_content(cls, value: str) -> tuple[ContentPart, ...]:
        raw_parts = cls._deserialize(value)

        if not isinstance(raw_parts, list):
            raise MemorySerializationError("Stored message content must be a list.")

        parts = []

        try:
            for part in raw_parts:
                if not isinstance(part, dict):
                    raise MemorySerializationError(
                        "Stored content part must be an object."
                    )

                content_type = part.get("type")

                if content_type == "text":
                    parts.append(
                        TextContent(
                            text=part["text"],
                            source=part.get("source"),
                        )
                    )
                elif content_type == "image":
                    parts.append(
                        ImageContent(
                            uri=part["uri"],
                            detail=part.get("detail", "auto"),
                        )
                    )
                elif content_type == "file":
                    parts.append(
                        FileContent(
                            uri=part["uri"],
                            mime_type=part["mime_type"],
                            filename=part.get("filename"),
                        )
                    )
                else:
                    raise MemorySerializationError(
                        f"Unsupported stored content type: {content_type!r}."
                    )

        except (KeyError, TypeError, ValueError) as exc:
            if isinstance(exc, MemorySerializationError):
                raise

            raise MemorySerializationError(
                "Stored message content is invalid."
            ) from exc

        return tuple(parts)

    @classmethod
    def _message_to_row(cls, message: Message) -> tuple:
        return (
            message.role.value,
            cls._serialize_content(message),
            message.name,
            message.tool_call_id,
            cls._serialize(message.tool_calls),
        )

    @classmethod
    def _message_from_row(cls, row: sqlite3.Row) -> Message:
        tool_calls = cls._deserialize(row["tool_calls"])

        if not isinstance(tool_calls, list):
            raise MemorySerializationError("Stored tool calls must be a list.")

        try:
            return Message(
                role=MessageRole(row["role"]),
                content=cls._deserialize_content(row["content"]),
                name=row["name"],
                tool_call_id=row["tool_call_id"],
                tool_calls=tuple(tool_calls),
            )
        except (TypeError, ValueError) as exc:
            raise MemorySerializationError(
                "Stored message could not be reconstructed."
            ) from exc

    @classmethod
    def _session_from_row(cls, row: sqlite3.Row) -> SessionRecord:
        return SessionRecord(
            id=row["id"],
            user_id=row["user_id"],
            created_at=cls._parse_timestamp(row["created_at"]),
            updated_at=cls._parse_timestamp(row["updated_at"]),
            metadata=cls._deserialize(row["metadata"]),
        )

    @classmethod
    def _memory_from_row(cls, row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=row["id"],
            content=row["content"],
            user_id=row["user_id"],
            session_id=row["session_id"],
            tags=tuple(cls._deserialize(row["tags"])),
            created_at=cls._parse_timestamp(row["created_at"]),
            updated_at=cls._parse_timestamp(row["updated_at"]),
            metadata=cls._deserialize(row["metadata"]),
        )

    # Session operations

    async def create(self, session: SessionRecord) -> SessionRecord:
        return await asyncio.to_thread(self._create_session, session)

    def _create_session(self, session: SessionRecord) -> SessionRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO sessions (
                        id, user_id, created_at, updated_at, metadata
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        session.id,
                        session.user_id,
                        self._timestamp(session.created_at),
                        self._timestamp(session.updated_at),
                        self._serialize(session.metadata),
                    ),
                )
            return session
        except sqlite3.IntegrityError as exc:
            raise MemoryPersistenceError(
                f"Session {session.id!r} already exists or is invalid."
            ) from exc
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not create session.") from exc

    async def get_session(self, session_id: str) -> SessionRecord | None:
        return await asyncio.to_thread(self._get_session, session_id)

    def _get_session(self, session_id: str) -> SessionRecord | None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT * FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

            return self._session_from_row(row) if row else None
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not retrieve session.") from exc

    async def update(self, session: SessionRecord) -> SessionRecord:
        return await asyncio.to_thread(self._update_session, session)

    def _update_session(self, session: SessionRecord) -> SessionRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    UPDATE sessions
                    SET user_id = ?, updated_at = ?, metadata = ?
                    WHERE id = ?
                    """,
                    (
                        session.user_id,
                        self._timestamp(session.updated_at),
                        self._serialize(session.metadata),
                        session.id,
                    ),
                )

                if cursor.rowcount == 0:
                    raise SessionNotFoundError(
                        f"Session {session.id!r} does not exist."
                    )

            return session
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not update session.") from exc

    async def delete_session(self, session_id: str) -> bool:
        return await asyncio.to_thread(self._delete_session, session_id)

    def _delete_session(self, session_id: str) -> bool:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "DELETE FROM sessions WHERE id = ?",
                    (session_id,),
                )
            return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not delete session.") from exc

    async def append_message(
        self,
        session_id: str,
        message: Message,
    ) -> None:
        await asyncio.to_thread(
            self._append_message,
            session_id,
            message,
        )

    def _append_message(self, session_id: str, message: Message) -> None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                exists = connection.execute(
                    "SELECT 1 FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

                if exists is None:
                    raise SessionNotFoundError(
                        f"Session {session_id!r} does not exist."
                    )

                connection.execute(
                    """
                    INSERT INTO messages (
                        session_id, role, content, name,
                        tool_call_id, tool_calls
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (session_id, *self._message_to_row(message)),
                )

                connection.execute(
                    """
                    UPDATE sessions
                    SET updated_at = ?
                    WHERE id = ?
                    """,
                    (self._timestamp(datetime.now(UTC)), session_id),
                )

        except (SessionNotFoundError, MemorySerializationError):
            raise
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not append session message.") from exc

    async def list_messages(self, session_id: str) -> tuple[Message, ...]:
        return await asyncio.to_thread(self._list_messages, session_id)

    def _list_messages(self, session_id: str) -> tuple[Message, ...]:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                exists = connection.execute(
                    "SELECT 1 FROM sessions WHERE id = ?",
                    (session_id,),
                ).fetchone()

                if exists is None:
                    raise SessionNotFoundError(
                        f"Session {session_id!r} does not exist."
                    )

                rows = connection.execute(
                    """
                    SELECT * FROM messages
                    WHERE session_id = ?
                    ORDER BY id ASC
                    """,
                    (session_id,),
                ).fetchall()

            return tuple(self._message_from_row(row) for row in rows)
        except sqlite3.Error as exc:
            raise MemoryPersistenceError(
                "Could not retrieve session messages."
            ) from exc

    # Long-term memory operations

    async def save(self, memory: MemoryRecord) -> MemoryRecord:
        return await asyncio.to_thread(self._save_memory, memory)

    def _save_memory(self, memory: MemoryRecord) -> MemoryRecord:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO memories (
                        id, content, user_id, session_id, tags,
                        created_at, updated_at, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        content = excluded.content,
                        user_id = excluded.user_id,
                        session_id = excluded.session_id,
                        tags = excluded.tags,
                        updated_at = excluded.updated_at,
                        metadata = excluded.metadata
                    """,
                    (
                        memory.id,
                        memory.content,
                        memory.user_id,
                        memory.session_id,
                        self._serialize(memory.tags),
                        self._timestamp(memory.created_at),
                        self._timestamp(memory.updated_at),
                        self._serialize(memory.metadata),
                    ),
                )

            return memory
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not save memory.") from exc

    async def get_memory(self, memory_id: str) -> MemoryRecord | None:
        return await asyncio.to_thread(self._get_memory, memory_id)

    def _get_memory(self, memory_id: str) -> MemoryRecord | None:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT * FROM memories WHERE id = ?",
                    (memory_id,),
                ).fetchone()

            return self._memory_from_row(row) if row else None
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not retrieve memory.") from exc

    async def search(self, query: MemoryQuery) -> tuple[MemoryRecord, ...]:
        return await asyncio.to_thread(self._search_memories, query)

    def _search_memories(
        self,
        query: MemoryQuery,
    ) -> tuple[MemoryRecord, ...]:
        self._ensure_initialized()

        conditions = []
        parameters: list[object] = []

        if query.user_id is not None:
            conditions.append("user_id = ?")
            parameters.append(query.user_id)

        if query.session_id is not None:
            conditions.append("session_id = ?")
            parameters.append(query.session_id)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        try:
            with self._connect() as connection:
                rows = connection.execute(
                    f"""
                    SELECT * FROM memories
                    {where}
                    ORDER BY updated_at DESC, id ASC
                    """,
                    parameters,
                ).fetchall()

            records = tuple(self._memory_from_row(row) for row in rows)

            if query.tags:
                requested_tags = set(query.tags)
                records = tuple(
                    record
                    for record in records
                    if requested_tags.issubset(set(record.tags))
                )

            return records[: query.limit]

        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not search memories.") from exc

    async def delete_memory(self, memory_id: str) -> bool:
        """Delete a memory record by ID."""

        return await asyncio.to_thread(self._delete_memory, memory_id)

    def _delete_memory(self, memory_id: str) -> bool:
        self._ensure_initialized()

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "DELETE FROM memories WHERE id = ?",
                    (memory_id,),
                )
            return cursor.rowcount > 0
        except sqlite3.Error as exc:
            raise MemoryPersistenceError("Could not delete memory.") from exc
