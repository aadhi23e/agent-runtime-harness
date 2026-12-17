"""Storage protocols for sessions and persistent memory."""

from __future__ import annotations

from typing import Protocol

from agent_runtime.context import Message
from agent_runtime.memory.records import (
    MemoryQuery,
    MemoryRecord,
    SessionRecord,
)


class SessionStore(Protocol):
    """Persistence interface for conversation sessions and their messages."""

    async def create(self, session: SessionRecord) -> SessionRecord:
        """Create and persist a session."""

    async def get_session(self, session_id: str) -> SessionRecord | None:
        """Retrieve a session by ID."""

    async def update(self, session: SessionRecord) -> SessionRecord:
        """Update an existing session."""

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and its associated messages."""

    async def append_message(self, session_id: str, message: Message) -> None:
        """Append a message to an existing session."""

    async def list_messages(self, session_id: str) -> tuple[Message, ...]:
        """Return messages belonging to a session in chronological order."""


class MemoryStore(Protocol):
    """Persistence and retrieval interface for long-term memory records."""

    async def save(self, memory: MemoryRecord) -> MemoryRecord:
        """Create or update a memory record."""

    async def get_memory(self, memory_id: str) -> MemoryRecord | None:
        """Retrieve a memory record by ID."""

    async def search(self, query: MemoryQuery) -> tuple[MemoryRecord, ...]:
        """Retrieve memory records matching explicit query filters."""

    async def delete_memory(self, memory_id: str) -> bool:
        """Delete a memory record by ID."""
