"""Content representations for normalized agent messages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class TextContent:
    """Text content, optionally associated with a source reference."""

    text: str
    source: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("Text content cannot be empty.")

        if self.source is not None and not self.source.strip():
            raise ValueError("Content source cannot be empty.")


@dataclass(frozen=True, slots=True)
class ImageContent:
    """Reference to an image supplied to a model."""

    uri: str
    detail: Literal["auto", "low", "high"] = "auto"

    def __post_init__(self) -> None:
        if not self.uri.strip():
            raise ValueError("Image URI cannot be empty.")


@dataclass(frozen=True, slots=True)
class FileContent:
    """Reference to an external file, such as a PDF or document."""

    uri: str
    mime_type: str
    filename: str | None = None

    def __post_init__(self) -> None:
        if not self.uri.strip():
            raise ValueError("File URI cannot be empty.")

        if not self.mime_type.strip():
            raise ValueError("File MIME type cannot be empty.")

        if self.filename is not None and not self.filename.strip():
            raise ValueError("Filename cannot be empty.")


type ContentPart = TextContent | ImageContent | FileContent
