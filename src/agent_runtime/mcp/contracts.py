"""Configuration and contracts for MCP connections."""

import re
from dataclasses import dataclass

from mcp.client.stdio import StdioServerParameters

_SERVER_NAME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")


@dataclass(frozen=True, slots=True)
class MCPServerConfig:
    """Configuration for connecting to an MCP server.

    A string transport represents a Streamable HTTP URL.
    StdioServerParameters represents a local stdio server process.
    """

    name: str
    transport: str | StdioServerParameters

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not _SERVER_NAME_PATTERN.fullmatch(
            self.name
        ):
            raise ValueError(
                "name must start with a letter and contain only "
                "letters, numbers, underscores, or hyphens."
            )

        if isinstance(self.transport, str):
            if not self.transport.strip():
                raise ValueError("transport URL must not be empty.")

            if not self.transport.startswith(("http://", "https://")):
                raise ValueError("String transports must use http:// or https://.")

        elif not isinstance(self.transport, StdioServerParameters):
            raise TypeError("transport must be a URL string or StdioServerParameters.")
