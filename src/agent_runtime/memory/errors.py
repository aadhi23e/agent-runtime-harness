"""Exceptions raised by the Memory component."""


class MemoryError(Exception):
    """Base exception for Memory component errors."""


class MemoryRecordError(MemoryError):
    """Raised when a memory record cannot be created or validated."""


class SessionNotFoundError(MemoryError):
    """Raised when a requested session does not exist."""


class MemoryNotFoundError(MemoryError):
    """Raised when a requested memory record does not exist."""


class MemoryPersistenceError(MemoryError):
    """Raised when a storage operation fails."""


class MemorySerializationError(MemoryPersistenceError):
    """Raised when a record cannot be serialized or deserialized."""
