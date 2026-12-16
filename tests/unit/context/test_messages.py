import pytest

from agent_runtime.context import (
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)


def test_create_text_message() -> None:
    message = Message(
        role=MessageRole.USER,
        content="Hello!",
    )

    assert message.role == MessageRole.USER
    assert message.content == (TextContent(text="Hello!"),)


def test_create_multimodal_message() -> None:
    message = Message(
        role=MessageRole.USER,
        content=[
            TextContent(text="Describe this image."),
            ImageContent(uri="file:///uploads/image.png"),
        ],
    )

    assert len(message.content) == 2
    assert isinstance(message.content[0], TextContent)
    assert isinstance(message.content[1], ImageContent)


def test_create_message_with_file_reference() -> None:
    message = Message(
        role=MessageRole.USER,
        content=[
            TextContent(text="Analyze this document."),
            FileContent(
                uri="file:///uploads/report.pdf",
                mime_type="application/pdf",
            ),
        ],
    )

    assert len(message.content) == 2
    assert isinstance(message.content[1], FileContent)


def test_message_content_is_normalized_to_tuple() -> None:
    message = Message(
        role=MessageRole.ASSISTANT,
        content=[TextContent(text="Hello!")],
    )

    assert isinstance(message.content, tuple)


def test_message_rejects_empty_content() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        Message(
            role=MessageRole.USER,
            content="",
        )


def test_message_rejects_empty_content_sequence() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        Message(
            role=MessageRole.USER,
            content=[],
        )


def test_message_rejects_invalid_role() -> None:
    with pytest.raises(ValueError, match="MessageRole"):
        Message(
            role="user",  # type: ignore[arg-type]
            content="Hello!",
        )


def test_message_rejects_unsupported_content() -> None:
    with pytest.raises(ValueError, match="unsupported content"):
        Message(
            role=MessageRole.USER,
            content=[object()],  # type: ignore[list-item]
        )


def test_tool_message_supports_tool_call_id() -> None:
    message = Message(
        role=MessageRole.TOOL,
        content="Calculation result: 42",
        name="calculator",
        tool_call_id="call_123",
    )

    assert message.role == MessageRole.TOOL
    assert message.name == "calculator"
    assert message.tool_call_id == "call_123"
