"""Tests for context budget management."""

import pytest

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBudget,
    ContextBudgetExceededError,
    ContextBuilder,
    ImageContent,
    Message,
    MessageRole,
)


def create_builder() -> ContextBuilder:
    return ContextBuilder(
        token_counter=ApproximateTokenCounter(
            characters_per_token=1,
            message_overhead_tokens=0,
        ),
    )


def test_calculate_input_token_limit() -> None:
    budget = ContextBudget(
        max_context_tokens=8192,
        reserved_output_tokens=2048,
        safety_margin_tokens=256,
    )

    assert budget.input_token_limit == 5888


@pytest.mark.parametrize(
    ("max_context", "reserved_output", "safety_margin"),
    [
        (0, 0, 0),
        (-1, 0, 0),
        (100, -1, 0),
        (100, 0, -1),
        (100, 100, 0),
        (100, 50, 50),
        (100, 60, 50),
    ],
)
def test_invalid_budget_configuration(
    max_context: int,
    reserved_output: int,
    safety_margin: int,
) -> None:
    with pytest.raises(ValueError):
        ContextBudget(
            max_context_tokens=max_context,
            reserved_output_tokens=reserved_output,
            safety_margin_tokens=safety_margin,
        )


def test_build_context_within_budget() -> None:
    builder = create_builder()

    result = builder.build(
        [
            Message(role=MessageRole.USER, content="Hello"),
        ],
        budget=ContextBudget(max_context_tokens=10),
    )

    assert len(result.messages) == 1
    assert result.token_usage.total_estimated_tokens == 5
    assert result.input_token_limit == 10
    assert result.budget_satisfied is True
    assert result.was_truncated is False


def test_remove_oldest_messages_first() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="old"),
        Message(role=MessageRole.ASSISTANT, content="middle"),
        Message(role=MessageRole.USER, content="now"),
    ]

    result = builder.build(
        messages,
        budget=ContextBudget(max_context_tokens=5),
    )

    assert result.messages == (messages[2],)
    assert result.dropped_messages == (messages[0], messages[1])
    assert result.was_truncated is True
    assert result.token_usage.total_estimated_tokens == 3
    assert result.budget_satisfied is True


def test_preserve_system_and_developer_instructions() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="old"),
        Message(role=MessageRole.ASSISTANT, content="response"),
        Message(role=MessageRole.USER, content="now"),
    ]

    result = builder.build(
        messages,
        system_instructions="system",
        developer_instructions="dev",
        budget=ContextBudget(max_context_tokens=12),
    )

    assert result.messages[0].role == MessageRole.SYSTEM
    assert result.messages[1].role == MessageRole.DEVELOPER
    assert result.messages[-1] == messages[-1]

    assert all(
        message.role
        not in {
            MessageRole.SYSTEM,
            MessageRole.DEVELOPER,
        }
        for message in result.dropped_messages
    )


def test_preserve_latest_message() -> None:
    builder = create_builder()

    latest_message = Message(
        role=MessageRole.USER,
        content="latest",
    )

    with pytest.raises(ContextBudgetExceededError):
        builder.build(
            [latest_message],
            budget=ContextBudget(max_context_tokens=3),
        )


def test_raise_when_instructions_exceed_budget() -> None:
    builder = create_builder()

    with pytest.raises(ContextBudgetExceededError):
        builder.build(
            [],
            system_instructions="This instruction is too long.",
            budget=ContextBudget(max_context_tokens=5),
        )


def test_incomplete_estimate_does_not_claim_budget_satisfaction() -> None:
    builder = ContextBuilder(
        token_counter=ApproximateTokenCounter(
            characters_per_token=1,
            message_overhead_tokens=0,
        ),
    )

    result = builder.build(
        [
            Message(
                role=MessageRole.USER,
                content=[
                    ImageContent(uri="file:///tmp/image.png"),
                ],
            ),
        ],
        budget=ContextBudget(max_context_tokens=100),
    )

    assert result.token_usage.is_complete is False
    assert result.token_usage.is_approximate is True
    assert result.budget_satisfied is None


def test_budget_removal_preserves_message_order() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="first"),
        Message(role=MessageRole.ASSISTANT, content="second"),
        Message(role=MessageRole.USER, content="third"),
    ]

    result = builder.build(
        messages,
        budget=ContextBudget(max_context_tokens=5),
    )

    assert result.messages == (messages[2],)
    assert result.dropped_messages == (messages[0], messages[1])


def test_budget_does_not_mutate_input_messages() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="old"),
        Message(role=MessageRole.USER, content="latest"),
    ]

    original_messages = tuple(messages)

    builder.build(
        messages,
        budget=ContextBudget(max_context_tokens=10),
    )

    assert tuple(messages) == original_messages
