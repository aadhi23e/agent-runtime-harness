"""Integration tests for the context management engine."""

import pytest

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBudget,
    ContextBudgetExceededError,
    ContextBuilder,
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)


def create_builder() -> ContextBuilder:
    return ContextBuilder(
        token_counter=ApproximateTokenCounter(
            characters_per_token=1,
            message_overhead_tokens=0,
        ),
    )


def test_complete_context_building_workflow() -> None:
    """Instructions, history, token counting and truncation work together."""

    builder = create_builder()

    old_user_message = Message(
        role=MessageRole.USER,
        content="old",
    )
    old_assistant_message = Message(
        role=MessageRole.ASSISTANT,
        content="reply",
    )
    current_message = Message(
        role=MessageRole.USER,
        content="now",
    )

    result = builder.build(
        messages=[
            old_user_message,
            old_assistant_message,
            current_message,
        ],
        system_instructions="S",
        developer_instructions="D",
        budget=ContextBudget(
            max_context_tokens=8,
            reserved_output_tokens=2,
        ),
    )

    assert result.messages == (
        Message(role=MessageRole.SYSTEM, content="S"),
        Message(role=MessageRole.DEVELOPER, content="D"),
        current_message,
    )

    assert result.dropped_messages == (
        old_user_message,
        old_assistant_message,
    )

    assert result.token_usage.total_estimated_tokens == 5
    assert result.input_token_limit == 6
    assert result.budget_satisfied is True
    assert result.was_truncated is True


def test_multimodal_context_preserves_all_content() -> None:
    """Image and file references survive context construction."""

    builder = create_builder()

    content = [
        TextContent(text="Analyze these files."),
        ImageContent(uri="file:///tmp/image.png"),
        FileContent(
            uri="file:///tmp/document.pdf",
            mime_type="application/pdf",
            filename="document.pdf",
        ),
    ]

    message = Message(
        role=MessageRole.USER,
        content=content,
    )

    result = builder.build(
        messages=[message],
        budget=ContextBudget(max_context_tokens=100),
    )

    assert result.messages[0].content == tuple(content)
    assert result.token_usage.is_approximate is True
    assert result.token_usage.is_complete is False
    assert result.token_usage.uncounted_content_parts == 2
    assert result.budget_satisfied is None


def test_context_without_budget_preserves_all_messages() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="First message"),
        Message(role=MessageRole.ASSISTANT, content="First response"),
        Message(role=MessageRole.USER, content="Second message"),
    ]

    result = builder.build(messages)

    assert result.messages == tuple(messages)
    assert result.dropped_messages == ()
    assert result.was_truncated is False
    assert result.input_token_limit is None
    assert result.budget_satisfied is None


def test_empty_context_with_budget() -> None:
    builder = create_builder()

    result = builder.build(
        messages=[],
        budget=ContextBudget(max_context_tokens=100),
    )

    assert result.messages == ()
    assert result.token_usage.total_estimated_tokens == 0
    assert result.budget_satisfied is True
    assert result.was_truncated is False


def test_required_context_cannot_fit() -> None:
    builder = create_builder()

    current_message = Message(
        role=MessageRole.USER,
        content="important request",
    )

    with pytest.raises(ContextBudgetExceededError):
        builder.build(
            messages=[current_message],
            system_instructions="required instructions",
            budget=ContextBudget(max_context_tokens=5),
        )
