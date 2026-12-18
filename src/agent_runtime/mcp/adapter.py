"""Bridge MCP tools into the existing Tool Engine."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from agent_runtime.mcp.client import MCPClientConnection
from agent_runtime.mcp.contracts import MCPServerConfig
from agent_runtime.mcp.errors import (
    MCPConnectionError,
    MCPRemoteToolError,
    MCPToolRegistrationError,
)
from agent_runtime.models.contracts import ToolDefinition
from agent_runtime.tools.registry import ToolRegistry


class MCPToolAdapter:
    """Convert discovered MCP tools into registered SDK tools."""

    def __init__(
        self,
        connection: MCPClientConnection,
        registry: ToolRegistry,
    ) -> None:
        self._connection = connection
        self._registry = registry

    @staticmethod
    def _qualified_name(server_name: str, tool_name: str) -> str:
        """Create a collision-resistant name for a remote tool."""

        return f"{server_name}__{tool_name}"

    @staticmethod
    def _build_definition(
        server_name: str,
        remote_tool: Any,
    ) -> ToolDefinition:
        """Convert an MCP tool definition into the SDK contract."""

        name = getattr(remote_tool, "name", None)
        if not isinstance(name, str) or not name.strip():
            raise MCPToolRegistrationError(
                "MCP server returned a tool with an invalid name."
            )

        schema = getattr(remote_tool, "inputSchema", None)

        if schema is None:
            schema = getattr(remote_tool, "input_schema", None)

        if not isinstance(schema, Mapping):
            raise MCPToolRegistrationError(
                f"MCP tool '{name}' has no valid input schema."
            )

        description = getattr(remote_tool, "description", None) or ""

        if not isinstance(description, str):
            description = str(description)

        return ToolDefinition(
            name=MCPToolAdapter._qualified_name(server_name, name),
            description=description,
            parameters_schema=dict(schema),
        )

    def _build_callable(
        self,
        remote_name: str,
    ) -> Callable[..., Awaitable[object]]:
        """Build an async callable that invokes a remote MCP tool."""

        async def invoke(**arguments: object) -> object:
            try:
                return await self._connection.call_tool(
                    remote_name,
                    dict(arguments),
                )
            except MCPRemoteToolError:
                raise
            except Exception as exc:
                raise MCPRemoteToolError(
                    f"Remote MCP tool '{remote_name}' failed: {exc}"
                ) from exc

        return invoke

    async def register_tools(self) -> tuple[str, ...]:
        """Discover and register all tools from this MCP server.

        Registered tools use the existing ToolRegistry. Consequently,
        ToolExecutor still handles argument validation, permissions,
        approval, timeout, and output validation.
        """

        if not self._connection.connected:
            raise MCPConnectionError(
                f"MCP server '{self._connection.config.name}' "
                "must be connected before registering tools."
            )

        remote_tools = await self._connection.list_tools()

        definitions: list[tuple[ToolDefinition, str]] = []

        try:
            for remote_tool in remote_tools:
                definition = self._build_definition(
                    self._connection.config.name,
                    remote_tool,
                )

                if definition.name in self._registry:
                    raise MCPToolRegistrationError(
                        f"Tool '{definition.name}' is already registered."
                    )

                remote_name = remote_tool.name
                definitions.append((definition, remote_name))

        except MCPToolRegistrationError:
            raise
        except Exception as exc:
            raise MCPToolRegistrationError(
                f"Could not convert MCP tools: {exc}"
            ) from exc

        registered_names: list[str] = []

        for definition, remote_name in definitions:
            try:
                self._registry.register(
                    definition=definition,
                    function=self._build_callable(remote_name),
                )
            except Exception as exc:
                raise MCPToolRegistrationError(
                    f"Could not register MCP tool '{definition.name}': {exc}"
                ) from exc

            registered_names.append(definition.name)

        return tuple(registered_names)


class MCPManager:
    """Manage multiple MCP server connections and tool registrations."""

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry
        self._connections: dict[str, MCPClientConnection] = {}

    @property
    def connections(self) -> Mapping[str, MCPClientConnection]:
        """Expose a read-only view of managed connections."""

        return dict(self._connections)

    async def connect_server(
        self,
        config: MCPServerConfig,
    ) -> tuple[str, ...]:
        """Connect to a server and register its available tools."""

        if config.name in self._connections:
            raise MCPConnectionError(f"MCP server '{config.name}' is already managed.")

        connection = MCPClientConnection(config)

        await connection.connect()

        try:
            adapter = MCPToolAdapter(connection, self._registry)
            registered = await adapter.register_tools()
        except Exception:
            await connection.close()
            raise

        self._connections[config.name] = connection

        return registered

    async def disconnect_server(self, name: str) -> None:
        """Disconnect a server and remove its managed connection."""

        connection = self._connections.pop(name, None)

        if connection is None:
            return

        await connection.close()

    async def close(self) -> None:
        """Close all managed MCP connections."""

        connections = tuple(self._connections.values())
        self._connections.clear()

        errors: list[Exception] = []

        for connection in connections:
            try:
                await connection.close()
            except Exception as exc:
                errors.append(exc)

        if errors:
            raise ExceptionGroup(
                "One or more MCP connections failed to close.",
                errors,
            )
