"""Normalized message representation for agent conversations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from agent_runtime.context.content import (
    ContentPart,
    FileContent,
    ImageContent,
    TextContent,
)


class MessageRole(StrEnum):
    """Supported conversation message roles."""

    SYSTEM = "system"
    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class Message:
    """A normalized conversation message."""

    role: MessageRole
    content: str | Sequence[ContentPart]
    name: str | None = None
    tool_call_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.role, MessageRole):
            raise ValueError("Message role must be a MessageRole.")

        if isinstance(self.content, str):
            normalized_content: tuple[ContentPart, ...] = (
                TextContent(text=self.content),
            )
        else:
            normalized_content = tuple(self.content)

        if not normalized_content:
            raise ValueError("Message content cannot be empty.")

        supported_types = (TextContent, ImageContent, FileContent)

        if not all(isinstance(part, supported_types) for part in normalized_content):
            raise ValueError("Message contains an unsupported content part.")

        if self.name is not None and not self.name.strip():
            raise ValueError("Message name cannot be empty.")

        if self.tool_call_id is not None and not self.tool_call_id.strip():
            raise ValueError("Tool call ID cannot be empty.")

        object.__setattr__(self, "content", normalized_content)
