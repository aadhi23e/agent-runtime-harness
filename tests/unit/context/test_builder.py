"""Tests for context construction."""

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    ImageContent,
    Message,
    MessageRole,
)


def create_builder() -> ContextBuilder:
    return ContextBuilder(
        token_counter=ApproximateTokenCounter(),
    )


def test_build_context_with_all_message_types() -> None:
    builder = create_builder()

    messages = [
        Message(
            role=MessageRole.USER,
            content="Hello!",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="How can I help?",
        ),
    ]

    result = builder.build(
        messages,
        system_instructions="You are a helpful assistant.",
        developer_instructions="Be concise.",
    )

    assert len(result.messages) == 4

    assert result.messages[0].role == MessageRole.SYSTEM
    assert result.messages[1].role == MessageRole.DEVELOPER
    assert result.messages[2].role == MessageRole.USER
    assert result.messages[3].role == MessageRole.ASSISTANT


def test_build_context_without_instructions() -> None:
    builder = create_builder()

    messages = [
        Message(
            role=MessageRole.USER,
            content="Hello!",
        )
    ]

    result = builder.build(messages)

    assert len(result.messages) == 1
    assert result.messages[0].role == MessageRole.USER


def test_build_context_with_system_instruction_only() -> None:
    builder = create_builder()

    result = builder.build(
        [],
        system_instructions="Follow the system instructions.",
    )

    assert len(result.messages) == 1
    assert result.messages[0].role == MessageRole.SYSTEM


def test_build_context_preserves_message_order() -> None:
    builder = create_builder()

    messages = [
        Message(role=MessageRole.USER, content="First"),
        Message(role=MessageRole.ASSISTANT, content="Second"),
        Message(role=MessageRole.USER, content="Third"),
    ]

    result = builder.build(messages)

    assert result.messages[0].content[0].text == "First"
    assert result.messages[1].content[0].text == "Second"
    assert result.messages[2].content[0].text == "Third"


def test_build_context_preserves_multimodal_content() -> None:
    builder = create_builder()

    image = ImageContent(uri="file:///tmp/image.png")

    messages = [
        Message(
            role=MessageRole.USER,
            content=[image],
        )
    ]

    result = builder.build(messages)

    assert result.messages[0].content[0] == image


def test_build_context_calculates_token_usage() -> None:
    builder = create_builder()

    result = builder.build(
        [
            Message(
                role=MessageRole.USER,
                content="Hello world!",
            )
        ]
    )

    assert result.token_usage.text_tokens == 3
    assert result.token_usage.message_overhead_tokens == 4
    assert result.token_usage.total_estimated_tokens == 7
    assert result.token_usage.is_approximate is True


def test_build_context_reports_incomplete_estimate() -> None:
    builder = create_builder()

    result = builder.build(
        [
            Message(
                role=MessageRole.USER,
                content=[
                    ImageContent(uri="file:///tmp/image.png"),
                ],
            )
        ]
    )

    assert result.token_usage.is_complete is False
    assert result.token_usage.is_approximate is True
    assert result.token_usage.uncounted_content_parts == 1


def test_build_context_does_not_mutate_input_messages() -> None:
    builder = create_builder()

    messages = [
        Message(
            role=MessageRole.USER,
            content="Hello!",
        )
    ]

    original_messages = tuple(messages)

    result = builder.build(
        messages,
        system_instructions="System instruction.",
    )

    assert tuple(messages) == original_messages
    assert len(result.messages) == 2


def test_build_context_with_empty_messages() -> None:
    builder = create_builder()

    result = builder.build([])

    assert result.messages == ()
    assert result.token_usage.total_estimated_tokens == 0
    assert result.token_usage.is_approximate is True
    assert result.token_usage.is_complete is True
