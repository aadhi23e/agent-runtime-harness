"""Tests for MCP tool registration and Tool Engine integration."""

from types import SimpleNamespace

import pytest

from agent_runtime.mcp import (
    MCPConnectionError,
    MCPManager,
    MCPServerConfig,
    MCPToolAdapter,
    MCPToolRegistrationError,
)
from agent_runtime.models.contracts import ToolCall
from agent_runtime.tools import ToolExecutor, ToolRegistry


def make_remote_tool(
    name: str = "read_file",
    description: str = "Read a file.",
    schema: dict[str, object] | None = None,
) -> SimpleNamespace:
    """Create a fake MCP tool definition."""

    return SimpleNamespace(
        name=name,
        description=description,
        inputSchema=schema
        or {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    )


class FakeConnection:
    """Fake MCP connection used by adapter tests."""

    def __init__(
        self,
        server_name: str = "filesystem",
        tools: tuple[object, ...] | None = None,
    ) -> None:
        self.config = MCPServerConfig(
            name=server_name,
            transport="http://localhost:8000/mcp",
        )

        self.connected = True
        self.tools = tools or (make_remote_tool(),)
        self.call_result: object = {"content": "file contents"}
        self.called_name: str | None = None
        self.called_arguments: dict[str, object] | None = None

    async def list_tools(self) -> tuple[object, ...]:
        return self.tools

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, object],
    ) -> object:
        self.called_name = name
        self.called_arguments = arguments
        return self.call_result


@pytest.mark.asyncio
async def test_adapter_requires_connected_server() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()
    connection.connected = False

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    with pytest.raises(MCPConnectionError):
        await adapter.register_tools()


@pytest.mark.asyncio
async def test_register_tools_creates_namespaced_tool() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    registered = await adapter.register_tools()

    assert registered == ("filesystem__read_file",)
    assert "filesystem__read_file" in registry


@pytest.mark.asyncio
async def test_register_tools_preserves_description() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    definition = registry.get("filesystem__read_file").definition

    assert definition.description == "Read a file."


@pytest.mark.asyncio
async def test_register_tools_preserves_input_schema() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    definition = registry.get("filesystem__read_file").definition

    assert definition.parameters_schema["required"] == ["path"]
    assert definition.parameters_schema["additionalProperties"] is False


@pytest.mark.asyncio
async def test_register_tools_rejects_duplicate_name() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    with pytest.raises(MCPToolRegistrationError, match="already registered"):
        await adapter.register_tools()


@pytest.mark.asyncio
async def test_register_tools_rejects_invalid_remote_schema() -> None:
    registry = ToolRegistry()
    connection = FakeConnection(
        tools=(
            make_remote_tool(
                schema={
                    "type": "invalid-json-schema-type",
                }
            ),
        )
    )

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    with pytest.raises(MCPToolRegistrationError):
        await adapter.register_tools()

    assert len(registry) == 0


@pytest.mark.asyncio
async def test_registered_tool_invokes_remote_server() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call-001",
            name="filesystem__read_file",
            arguments={"path": "/tmp/example.txt"},
        )
    )

    assert result.success is True
    assert result.result == {"content": "file contents"}
    assert connection.called_name == "read_file"
    assert connection.called_arguments == {
        "path": "/tmp/example.txt",
    }


@pytest.mark.asyncio
async def test_registered_tool_validates_arguments_before_remote_call() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call-002",
            name="filesystem__read_file",
            arguments={"path": 123},
        )
    )

    assert result.success is False
    assert result.error_type == "ToolArgumentValidationError"
    assert connection.called_name is None


@pytest.mark.asyncio
async def test_registered_tool_propagates_remote_error() -> None:
    registry = ToolRegistry()
    connection = FakeConnection()
    connection.call_result = {"error": "remote failure"}

    async def fail_call(
        name: str,
        arguments: dict[str, object],
    ) -> object:
        raise RuntimeError("remote failure")

    connection.call_tool = fail_call  # type: ignore[method-assign]

    adapter = MCPToolAdapter(connection, registry)  # type: ignore[arg-type]

    await adapter.register_tools()

    executor = ToolExecutor(registry)

    result = await executor.execute(
        ToolCall(
            id="call-003",
            name="filesystem__read_file",
            arguments={"path": "/tmp/example.txt"},
        )
    )

    assert result.success is False
    assert result.error_type == "MCPRemoteToolError"


@pytest.mark.asyncio
async def test_manager_connects_and_registers_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ToolRegistry()
    manager = MCPManager(registry)

    connection = FakeConnection()

    async def fake_connect() -> None:
        connection.connected = True

    async def fake_close() -> None:
        connection.connected = False

    monkeypatch.setattr(
        "agent_runtime.mcp.adapter.MCPClientConnection",
        lambda config: connection,
    )

    monkeypatch.setattr(connection, "connect", fake_connect, raising=False)
    monkeypatch.setattr(connection, "close", fake_close, raising=False)

    registered = await manager.connect_server(
        MCPServerConfig(
            name="filesystem",
            transport="http://localhost:8000/mcp",
        )
    )

    assert registered == ("filesystem__read_file",)
    assert "filesystem" in manager.connections


@pytest.mark.asyncio
async def test_manager_rejects_duplicate_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ToolRegistry()
    manager = MCPManager(registry)

    connection = FakeConnection()

    async def fake_connect() -> None:
        connection.connected = True

    async def fake_close() -> None:
        connection.connected = False

    monkeypatch.setattr(
        "agent_runtime.mcp.adapter.MCPClientConnection",
        lambda config: connection,
    )

    monkeypatch.setattr(connection, "connect", fake_connect, raising=False)
    monkeypatch.setattr(connection, "close", fake_close, raising=False)

    config = MCPServerConfig(
        name="filesystem",
        transport="http://localhost:8000/mcp",
    )

    await manager.connect_server(config)

    with pytest.raises(MCPConnectionError, match="already managed"):
        await manager.connect_server(config)


@pytest.mark.asyncio
async def test_manager_disconnects_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ToolRegistry()
    manager = MCPManager(registry)

    connection = FakeConnection()
    closed = False

    async def fake_connect() -> None:
        connection.connected = True

    async def fake_close() -> None:
        nonlocal closed
        closed = True
        connection.connected = False

    monkeypatch.setattr(
        "agent_runtime.mcp.adapter.MCPClientConnection",
        lambda config: connection,
    )

    monkeypatch.setattr(connection, "connect", fake_connect, raising=False)
    monkeypatch.setattr(connection, "close", fake_close, raising=False)

    await manager.connect_server(
        MCPServerConfig(
            name="filesystem",
            transport="http://localhost:8000/mcp",
        )
    )

    await manager.disconnect_server("filesystem")

    assert closed is True
    assert "filesystem" not in manager.connections


@pytest.mark.asyncio
async def test_manager_close_closes_all_connections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registry = ToolRegistry()
    manager = MCPManager(registry)

    connections: list[FakeConnection] = []

    def create_connection(config: MCPServerConfig) -> FakeConnection:
        connection = FakeConnection(config.name)
        connections.append(connection)
        return connection

    async def fake_connect(self: FakeConnection) -> None:
        self.connected = True

    async def fake_close(self: FakeConnection) -> None:
        self.connected = False

    monkeypatch.setattr(
        "agent_runtime.mcp.adapter.MCPClientConnection",
        create_connection,
    )

    monkeypatch.setattr(FakeConnection, "connect", fake_connect, raising=False)
    monkeypatch.setattr(FakeConnection, "close", fake_close, raising=False)

    for name in ("filesystem", "database"):
        await manager.connect_server(
            MCPServerConfig(
                name=name,
                transport="http://localhost:8000/mcp",
            )
        )

    await manager.close()

    assert len(connections) == 2
    assert all(not connection.connected for connection in connections)
    assert len(manager.connections) == 0
