"""Context construction and token budget management."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from agent_runtime.context.budget import ContextBudget
from agent_runtime.context.exceptions import ContextBudgetExceededError
from agent_runtime.context.messages import Message, MessageRole
from agent_runtime.context.token_counter import TokenCounter, TokenUsage


@dataclass(frozen=True, slots=True)
class BuiltContext:
    """A constructed context ready for model-layer processing."""

    messages: tuple[Message, ...]
    token_usage: TokenUsage
    input_token_limit: int | None
    budget_satisfied: bool | None
    dropped_messages: tuple[Message, ...]

    @property
    def was_truncated(self) -> bool:
        """Whether messages were removed to satisfy the budget."""
        return bool(self.dropped_messages)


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
        budget: ContextBudget | None = None,
    ) -> BuiltContext:
        """Construct context and optionally enforce an input token budget."""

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

        if budget is None:
            token_usage = self._token_counter.count_messages(context_messages)

            return BuiltContext(
                messages=tuple(context_messages),
                token_usage=token_usage,
                input_token_limit=None,
                budget_satisfied=None,
                dropped_messages=(),
            )

        return self._apply_budget(
            context_messages=context_messages,
            budget=budget,
        )

    def _apply_budget(
        self,
        context_messages: list[Message],
        budget: ContextBudget,
    ) -> BuiltContext:
        """Remove older messages until the estimated input fits."""

        input_token_limit = budget.input_token_limit
        remaining_messages = list(context_messages)
        dropped_messages: list[Message] = []

        while True:
            token_usage = self._token_counter.count_messages(remaining_messages)

            if token_usage.total_estimated_tokens <= input_token_limit:
                break

            removable_index = self._find_oldest_removable_message(remaining_messages)

            if removable_index is None:
                raise ContextBudgetExceededError(
                    "The required context cannot fit within the input "
                    f"budget of {input_token_limit} tokens. "
                    "System/developer instructions and the latest "
                    "conversation message are preserved."
                )

            dropped_messages.append(remaining_messages.pop(removable_index))

        budget_satisfied = (
            token_usage.total_estimated_tokens <= input_token_limit
            if token_usage.is_complete
            else None
        )

        return BuiltContext(
            messages=tuple(remaining_messages),
            token_usage=token_usage,
            input_token_limit=input_token_limit,
            budget_satisfied=budget_satisfied,
            dropped_messages=tuple(dropped_messages),
        )

    @staticmethod
    def _find_oldest_removable_message(
        messages: Sequence[Message],
    ) -> int | None:
        """Find the oldest message that is safe to remove by policy."""

        protected_roles = {
            MessageRole.SYSTEM,
            MessageRole.DEVELOPER,
        }

        latest_conversation_index = next(
            (
                index
                for index in range(len(messages) - 1, -1, -1)
                if messages[index].role not in protected_roles
            ),
            None,
        )

        for index, message in enumerate(messages):
            if message.role in protected_roles:
                continue

            if index == latest_conversation_index:
                continue

            return index

        return None
