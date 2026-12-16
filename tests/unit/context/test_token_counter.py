import pytest

from agent_runtime.context import (
    ApproximateTokenCounter,
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)


def test_count_text() -> None:
    counter = ApproximateTokenCounter()

    assert counter.count_text("Hello world!") == 3


def test_count_empty_text() -> None:
    counter = ApproximateTokenCounter()

    assert counter.count_text("") == 0


def test_count_message_text_and_overhead() -> None:
    counter = ApproximateTokenCounter(
        characters_per_token=4,
        message_overhead_tokens=4,
    )

    messages = [
        Message(
            role=MessageRole.USER,
            content="Hello world!",
        ),
    ]

    usage = counter.count_messages(messages)

    assert usage.text_tokens == 3
    assert usage.message_overhead_tokens == 4
    assert usage.total_estimated_tokens == 7
    assert usage.is_complete is True


def test_count_multiple_messages() -> None:
    counter = ApproximateTokenCounter()

    messages = [
        Message(role=MessageRole.USER, content="Hello!"),
        Message(role=MessageRole.ASSISTANT, content="Hi there!"),
    ]

    usage = counter.count_messages(messages)

    assert usage.text_tokens == 5
    assert usage.message_overhead_tokens == 8
    assert usage.total_estimated_tokens == 13


def test_image_without_estimate_is_uncounted() -> None:
    counter = ApproximateTokenCounter()

    messages = [
        Message(
            role=MessageRole.USER,
            content=[
                TextContent(text="Describe this."),
                ImageContent(uri="file:///image.png"),
            ],
        ),
    ]

    usage = counter.count_messages(messages)

    assert usage.uncounted_content_parts == 1
    assert usage.is_complete is False


def test_image_with_configured_estimate() -> None:
    counter = ApproximateTokenCounter(
        image_token_estimate=256,
    )

    messages = [
        Message(
            role=MessageRole.USER,
            content=[
                TextContent(text="Describe this."),
                ImageContent(uri="file:///image.png"),
            ],
        ),
    ]

    usage = counter.count_messages(messages)

    assert usage.text_tokens == 4
    assert usage.multimodal_estimated_tokens == 256
    assert usage.total_estimated_tokens == 264
    assert usage.uncounted_content_parts == 0
    assert usage.is_complete is True


def test_file_reference_is_uncounted() -> None:
    counter = ApproximateTokenCounter()

    messages = [
        Message(
            role=MessageRole.USER,
            content=[
                TextContent(text="Summarize this document."),
                FileContent(
                    uri="file:///report.pdf",
                    mime_type="application/pdf",
                ),
            ],
        ),
    ]

    usage = counter.count_messages(messages)

    assert usage.uncounted_content_parts == 1
    assert usage.is_complete is False


def test_custom_characters_per_token() -> None:
    counter = ApproximateTokenCounter(
        characters_per_token=2,
    )

    assert counter.count_text("Hello") == 3


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        (
            {"characters_per_token": 0},
            "characters_per_token",
        ),
        (
            {"message_overhead_tokens": -1},
            "message_overhead_tokens",
        ),
        (
            {"image_token_estimate": -1},
            "image_token_estimate",
        ),
    ],
)
def test_invalid_configuration(
    kwargs: dict[str, int],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        ApproximateTokenCounter(**kwargs)
