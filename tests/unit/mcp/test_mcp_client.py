"""Tests for MCP client connection and remote operations."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import agent_runtime.mcp.client as client_module
from agent_runtime.mcp import (
    MCPClientConnection,
    MCPConnectionError,
    MCPNotConnectedError,
    MCPRemoteToolError,
    MCPServerConfig,
    MCPToolDiscoveryError,
)


class FakeClient:
    """Fake MCP client for isolated unit tests."""

    def __init__(self, transport: object) -> None:
        self.transport = transport
        self.entered = False
        self.exited = False

        self.list_tools = AsyncMock(
            return_value=SimpleNamespace(
                tools=[
                    SimpleNamespace(
                        name="read_file",
                        description="Read a file.",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                            },
                            "required": ["path"],
                        },
                    )
                ]
            )
        )

        self.call_tool = AsyncMock(
            return_value=SimpleNamespace(
                is_error=False,
                structured_content={"text": "hello"},
                content=[],
            )
        )

    async def __aenter__(self) -> FakeClient:
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        self.exited = True


@pytest.fixture
def fake_client(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Replace the MCP SDK Client with a controllable fake."""

    state: dict[str, object] = {}

    def create_client(transport: object) -> FakeClient:
        client = FakeClient(transport)
        state["client"] = client
        return client

    monkeypatch.setattr(client_module, "Client", create_client)

    return state


@pytest.mark.asyncio
async def test_connect_streamable_http(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    client = fake_client["client"]

    assert connection.connected is True
    assert isinstance(client, FakeClient)
    assert client.entered is True
    assert client.transport == "http://localhost:8000/mcp"


@pytest.mark.asyncio
async def test_connect_stdio(
    fake_client: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    from mcp.client.stdio import StdioServerParameters

    parameters = StdioServerParameters(
        command="python",
        args=["server.py"],
    )

    captured: dict[str, object] = {}

    def fake_stdio_client(
        server_parameters: StdioServerParameters,
    ):
        captured["parameters"] = server_parameters

        @asynccontextmanager
        async def transport_context():
            yield object()

        return transport_context()

    monkeypatch.setattr(
        client_module,
        "stdio_client",
        fake_stdio_client,
    )

    connection = MCPClientConnection(
        MCPServerConfig(
            name="local",
            transport=parameters,
        )
    )

    await connection.connect()

    assert connection.connected is True
    assert isinstance(fake_client["client"], FakeClient)
    assert captured["parameters"] is parameters


@pytest.mark.asyncio
async def test_connect_rejects_duplicate_connection(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    with pytest.raises(MCPConnectionError):
        await connection.connect()


@pytest.mark.asyncio
async def test_connect_normalizes_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_client(transport: object) -> object:
        raise RuntimeError("connection failed")

    monkeypatch.setattr(client_module, "Client", fail_client)

    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    with pytest.raises(MCPConnectionError, match="connection failed"):
        await connection.connect()

    assert connection.connected is False


@pytest.mark.asyncio
async def test_close_disconnects_client(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()
    client = fake_client["client"]

    await connection.close()

    assert connection.connected is False
    assert client.exited is True


@pytest.mark.asyncio
async def test_close_is_idempotent(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    await connection.close()
    await connection.close()

    assert connection.connected is False


@pytest.mark.asyncio
async def test_list_tools_requires_connection() -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    with pytest.raises(MCPNotConnectedError):
        await connection.list_tools()


@pytest.mark.asyncio
async def test_list_tools_returns_discovered_tools(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    tools = await connection.list_tools()

    assert len(tools) == 1
    assert tools[0].name == "read_file"

    client = fake_client["client"]
    client.list_tools.assert_awaited_once()


@pytest.mark.asyncio
async def test_list_tools_normalizes_discovery_error(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    client = fake_client["client"]
    client.list_tools.side_effect = RuntimeError("discovery failed")

    with pytest.raises(MCPToolDiscoveryError, match="discovery failed"):
        await connection.list_tools()


@pytest.mark.asyncio
async def test_call_tool_returns_structured_content(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    result = await connection.call_tool(
        "read_file",
        {"path": "/tmp/example.txt"},
    )

    assert result == {"text": "hello"}

    client = fake_client["client"]
    client.call_tool.assert_awaited_once_with(
        "read_file",
        {"path": "/tmp/example.txt"},
    )


@pytest.mark.asyncio
async def test_call_tool_returns_serialized_content(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    client = fake_client["client"]
    client.call_tool.return_value = SimpleNamespace(
        is_error=False,
        structured_content=None,
        content=[
            SimpleNamespace(
                model_dump=lambda **kwargs: {
                    "type": "text",
                    "text": "hello",
                }
            )
        ],
    )

    result = await connection.call_tool("read_file", {})

    assert result == {
        "content": [
            {
                "type": "text",
                "text": "hello",
            }
        ]
    }


@pytest.mark.asyncio
async def test_call_tool_rejects_remote_error(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    client = fake_client["client"]
    client.call_tool.return_value = SimpleNamespace(
        is_error=True,
        structured_content=None,
        content=[
            SimpleNamespace(text="Permission denied"),
        ],
    )

    with pytest.raises(MCPRemoteToolError, match="Permission denied"):
        await connection.call_tool("read_file", {})


@pytest.mark.asyncio
async def test_call_tool_normalizes_transport_error(
    fake_client: dict[str, object],
) -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    await connection.connect()

    client = fake_client["client"]
    client.call_tool.side_effect = RuntimeError("transport failed")

    with pytest.raises(MCPRemoteToolError, match="transport failed"):
        await connection.call_tool("read_file", {})


@pytest.mark.asyncio
async def test_call_tool_requires_connection() -> None:
    connection = MCPClientConnection(
        MCPServerConfig(
            name="remote",
            transport="http://localhost:8000/mcp",
        )
    )

    with pytest.raises(MCPNotConnectedError):
        await connection.call_tool("read_file", {})
