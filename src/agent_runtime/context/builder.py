"""Context construction for normalized agent messages."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from agent_runtime.context.messages import Message, MessageRole
from agent_runtime.context.token_counter import TokenCounter, TokenUsage


@dataclass(frozen=True, slots=True)
class BuiltContext:
    """A constructed context ready for model-layer processing."""

    messages: tuple[Message, ...]
    token_usage: TokenUsage


class ContextBuilder:
    """Build model-ready context from instructions and messages."""

    def __init__(self, token_counter: TokenCounter) -> None:
        self._token_counter = token_counter

    def build(
        self,
        messages: Sequence[Message],
        *,
        system_instructions: str | None = None,
        developer_instructions: str | None = None,
    ) -> BuiltContext:
        """Construct context while preserving message structure and order."""

        context_messages: list[Message] = []

        if system_instructions is not None:
            context_messages.append(
                Message(
                    role=MessageRole.SYSTEM,
                    content=system_instructions,
                )
            )

        if developer_instructions is not None:
            context_messages.append(
                Message(
                    role=MessageRole.DEVELOPER,
                    content=developer_instructions,
                )
            )

        context_messages.extend(messages)

        normalized_messages = tuple(context_messages)
        token_usage = self._token_counter.count_messages(normalized_messages)

        return BuiltContext(
            messages=normalized_messages,
            token_usage=token_usage,
        )
