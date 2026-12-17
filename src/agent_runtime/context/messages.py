"""Normalized message representation for agent conversations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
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
    tool_calls: tuple[Mapping[str, object], ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not isinstance(self.role, MessageRole):
            raise ValueError("Message role must be a MessageRole.")

        raw_tool_calls = tuple(self.tool_calls)

        if not all(isinstance(call, Mapping) for call in raw_tool_calls):
            raise TypeError("tool_calls must contain mappings.")

        normalized_tool_calls = tuple(dict(call) for call in raw_tool_calls)

        if normalized_tool_calls and self.role != MessageRole.ASSISTANT:
            raise ValueError("Only assistant messages can contain tool calls.")

        for call in normalized_tool_calls:
            call_id = call.get("id")
            name = call.get("name")
            arguments = call.get("arguments")

            if not isinstance(call_id, str) or not call_id.strip():
                raise ValueError("Tool call history requires a valid ID.")

            if not isinstance(name, str) or not name.strip():
                raise ValueError("Tool call history requires a valid name.")

            if not isinstance(arguments, Mapping):
                raise ValueError("Tool call history requires mapping arguments.")

        if isinstance(self.content, str):
            normalized_content: tuple[ContentPart, ...] = (
                (TextContent(text=self.content),) if self.content.strip() else ()
            )
        else:
            normalized_content = tuple(self.content)

        if not normalized_content and not normalized_tool_calls:
            raise ValueError("Message content cannot be empty.")

        supported_types = (TextContent, ImageContent, FileContent)

        if not all(isinstance(part, supported_types) for part in normalized_content):
            raise ValueError("Message contains an unsupported content part.")

        if self.name is not None:
            if not isinstance(self.name, str) or not self.name.strip():
                raise ValueError("Message name cannot be empty.")

        if self.tool_call_id is not None:
            if not isinstance(self.tool_call_id, str) or not self.tool_call_id.strip():
                raise ValueError("Tool call ID cannot be empty.")

        object.__setattr__(self, "content", normalized_content)
        object.__setattr__(self, "tool_calls", normalized_tool_calls)
