"""Token counting interfaces and approximate implementation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil
from typing import Protocol

from agent_runtime.context.content import (
    FileContent,
    ImageContent,
    TextContent,
)
from agent_runtime.context.messages import Message


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Token usage estimate for a collection of messages."""

    total_estimated_tokens: int
    text_tokens: int
    multimodal_estimated_tokens: int
    message_overhead_tokens: int
    uncounted_content_parts: int
    is_approximate: bool

    @property
    def is_complete(self) -> bool:
        """Whether all content parts have a token estimate."""
        return self.uncounted_content_parts == 0


class TokenCounter(Protocol):
    """Contract for implementations that estimate or count message tokens."""

    def count_messages(
        self,
        messages: Sequence[Message],
    ) -> TokenUsage:
        """Count or estimate tokens for normalized messages."""
        ...


@dataclass(frozen=True, slots=True)
class ApproximateTokenCounter:
    """Estimate token usage using a character-based text heuristic."""

    characters_per_token: int = 4
    message_overhead_tokens: int = 4
    image_token_estimate: int | None = None

    def __post_init__(self) -> None:
        if self.characters_per_token <= 0:
            raise ValueError("characters_per_token must be greater than zero.")

        if self.message_overhead_tokens < 0:
            raise ValueError("message_overhead_tokens cannot be negative.")

        if self.image_token_estimate is not None and self.image_token_estimate < 0:
            raise ValueError("image_token_estimate cannot be negative.")

    def count_text(self, text: str) -> int:
        """Estimate tokens for a text string."""
        if not text:
            return 0

        return ceil(len(text) / self.characters_per_token)

    def count_messages(
        self,
        messages: Sequence[Message],
    ) -> TokenUsage:
        """Estimate token usage for normalized messages."""

        text_tokens = 0
        multimodal_estimated_tokens = 0
        overhead_tokens = 0
        uncounted_content_parts = 0

        for message in messages:
            overhead_tokens += self.message_overhead_tokens

            for part in message.content:
                if isinstance(part, TextContent):
                    text_tokens += self.count_text(part.text)

                elif isinstance(part, ImageContent):
                    if self.image_token_estimate is None:
                        uncounted_content_parts += 1
                    else:
                        multimodal_estimated_tokens += self.image_token_estimate

                elif isinstance(part, FileContent):
                    uncounted_content_parts += 1

        return TokenUsage(
            total_estimated_tokens=(
                text_tokens + multimodal_estimated_tokens + overhead_tokens
            ),
            text_tokens=text_tokens,
            multimodal_estimated_tokens=multimodal_estimated_tokens,
            message_overhead_tokens=overhead_tokens,
            uncounted_content_parts=uncounted_content_parts,
            is_approximate=True,
        )
