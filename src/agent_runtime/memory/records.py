"""Data records and query contracts for persistent memory."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime


def _utc_now() -> datetime:
    """Return the current UTC timestamp."""

    return datetime.now(UTC)


def _validate_timestamp(name: str, value: datetime) -> None:
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime")

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def _normalize_metadata(value: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("metadata must be a mapping")

    if not all(isinstance(key, str) and key.strip() for key in value):
        raise ValueError("metadata keys must be non-empty strings")

    return dict(value)


@dataclass(frozen=True, slots=True)
class SessionRecord:
    """Persistent metadata describing a conversation session."""

    id: str
    user_id: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("session id must not be empty")

        if self.user_id is not None:
            if not isinstance(self.user_id, str) or not self.user_id.strip():
                raise ValueError("user_id must be a non-empty string or None")

        _validate_timestamp("created_at", self.created_at)
        _validate_timestamp("updated_at", self.updated_at)

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        object.__setattr__(self, "metadata", _normalize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    """A persistent piece of information associated with an optional user or session."""

    id: str
    content: str
    user_id: str | None = None
    session_id: str | None = None
    tags: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("memory id must not be empty")

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("memory content must not be empty")

        for name, value in (
            ("user_id", self.user_id),
            ("session_id", self.session_id),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")

        if isinstance(self.tags, str):
            raise TypeError("tags must be a sequence of strings, not a string")

        normalized_tags = tuple(self.tags)

        if not all(isinstance(tag, str) and tag.strip() for tag in normalized_tags):
            raise ValueError("tags must contain non-empty strings")

        _validate_timestamp("created_at", self.created_at)
        _validate_timestamp("updated_at", self.updated_at)

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        object.__setattr__(self, "tags", normalized_tags)
        object.__setattr__(self, "metadata", _normalize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class MemoryQuery:
    """Explicit filters for retrieving stored memory records.

    Search is initially metadata/content-store driven. Semantic similarity
    search can be introduced by a future retrieval implementation.
    """

    user_id: str | None = None
    session_id: str | None = None
    tags: tuple[str, ...] = ()
    limit: int = 20

    def __post_init__(self) -> None:
        for name, value in (
            ("user_id", self.user_id),
            ("session_id", self.session_id),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"{name} must be a non-empty string or None")

        if isinstance(self.tags, str):
            raise TypeError("tags must be a sequence of strings, not a string")

        normalized_tags = tuple(self.tags)

        if not all(isinstance(tag, str) and tag.strip() for tag in normalized_tags):
            raise ValueError("tags must contain non-empty strings")

        if not isinstance(self.limit, int) or isinstance(self.limit, bool):
            raise TypeError("limit must be an integer")

        if self.limit <= 0:
            raise ValueError("limit must be positive")

        object.__setattr__(self, "tags", normalized_tags)
