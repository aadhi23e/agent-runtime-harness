import pytest

from agent_runtime.context import (
    FileContent,
    ImageContent,
    TextContent,
)


def test_create_text_content() -> None:
    content = TextContent(
        text="Hello world",
        source="document://example/page/1",
    )

    assert content.text == "Hello world"
    assert content.source == "document://example/page/1"


def test_create_image_content() -> None:
    content = ImageContent(
        uri="file:///uploads/image.png",
        detail="high",
    )

    assert content.uri == "file:///uploads/image.png"
    assert content.detail == "high"


def test_create_file_content() -> None:
    content = FileContent(
        uri="file:///uploads/document.pdf",
        mime_type="application/pdf",
        filename="document.pdf",
    )

    assert content.uri == "file:///uploads/document.pdf"
    assert content.mime_type == "application/pdf"
    assert content.filename == "document.pdf"


def test_text_content_rejects_empty_text() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        TextContent(text="   ")


def test_image_content_rejects_empty_uri() -> None:
    with pytest.raises(ValueError, match="URI cannot be empty"):
        ImageContent(uri=" ")


def test_file_content_rejects_empty_mime_type() -> None:
    with pytest.raises(ValueError, match="MIME type cannot be empty"):
        FileContent(
            uri="file:///uploads/document.pdf",
            mime_type=" ",
        )
