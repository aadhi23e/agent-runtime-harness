"""MCP client connection and remote tool operations."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from mcp import Client
from mcp.client.stdio import stdio_client

from agent_runtime.mcp.contracts import MCPServerConfig
from agent_runtime.mcp.errors import (
    MCPConnectionError,
    MCPNotConnectedError,
    MCPRemoteToolError,
    MCPToolDiscoveryError,
)


class MCPClientConnection:
    """Manage the lifecycle of one MCP server connection."""

    def __init__(self, config: MCPServerConfig) -> None:
        self.config = config
        self._client: Client | None = None

    @property
    def connected(self) -> bool:
        """Return whether the client has an active connection."""

        return self._client is not None

    async def connect(self) -> None:
        """Establish the MCP client connection."""

        if self.connected:
            raise MCPConnectionError(
                f"MCP server '{self.config.name}' is already connected."
            )

        try:
            if isinstance(self.config.transport, str):
                transport = self.config.transport
            else:
                transport = stdio_client(self.config.transport)

            client = Client(transport)
            await client.__aenter__()

        except Exception as exc:
            self._client = None
            raise MCPConnectionError(
                f"Failed to connect to MCP server '{self.config.name}': {exc}"
            ) from exc

        self._client = client

    async def close(self) -> None:
        """Close the MCP connection and release its transport."""

        client = self._client
        if client is None:
            return

        self._client = None

        try:
            await client.__aexit__(None, None, None)
        except Exception as exc:
            raise MCPConnectionError(
                f"Error closing MCP server '{self.config.name}': {exc}"
            ) from exc

    def _require_client(self) -> Client:
        """Return the connected client."""

        if self._client is None:
            raise MCPNotConnectedError(
                f"MCP server '{self.config.name}' is not connected."
            )

        return self._client

    async def list_tools(self) -> tuple[Any, ...]:
        """Discover tools exposed by the connected MCP server."""

        client = self._require_client()

        try:
            response = await client.list_tools()
        except Exception as exc:
            raise MCPToolDiscoveryError(
                f"Could not discover tools from '{self.config.name}': {exc}"
            ) from exc

        return tuple(response.tools)

    async def call_tool(
        self,
        name: str,
        arguments: Mapping[str, object],
    ) -> object:
        """Invoke a remote MCP tool and normalize its result."""

        client = self._require_client()

        try:
            response = await client.call_tool(name, dict(arguments))
        except Exception as exc:
            raise MCPRemoteToolError(
                f"MCP tool '{self.config.name}.{name}' failed: {exc}"
            ) from exc

        if response.is_error:
            messages = [
                block.text for block in response.content if hasattr(block, "text")
            ]

            detail = "; ".join(messages) or "The MCP server returned an error."

            raise MCPRemoteToolError(
                f"MCP tool '{self.config.name}.{name}' failed: {detail}"
            )

        structured_content = response.structured_content

        if structured_content is not None:
            return structured_content

        content = [block.model_dump(mode="json") for block in response.content]

        return {"content": content}
