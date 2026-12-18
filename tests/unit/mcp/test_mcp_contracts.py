"""Tests for MCP configuration contracts."""

import pytest
from mcp.client.stdio import StdioServerParameters

from agent_runtime.mcp.contracts import MCPServerConfig


def test_accepts_streamable_http_url() -> None:
    config = MCPServerConfig(
        name="remote",
        transport="http://localhost:8000/mcp",
    )

    assert config.name == "remote"
    assert config.transport == "http://localhost:8000/mcp"


def test_accepts_https_url() -> None:
    config = MCPServerConfig(
        name="remote",
        transport="https://example.com/mcp",
    )

    assert config.transport == "https://example.com/mcp"


def test_accepts_stdio_transport() -> None:
    transport = StdioServerParameters(
        command="python",
        args=["server.py"],
    )

    config = MCPServerConfig(
        name="local",
        transport=transport,
    )

    assert config.transport is transport


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        "123server",
        "-server",
        "server name",
        "server.name",
        "a" * 65,
    ],
)
def test_rejects_invalid_server_name(name: str) -> None:
    with pytest.raises(ValueError):
        MCPServerConfig(
            name=name,
            transport="http://localhost:8000/mcp",
        )


@pytest.mark.parametrize(
    "url",
    [
        "",
        " ",
        "localhost:8000/mcp",
        "ftp://localhost/mcp",
        "ws://localhost/mcp",
    ],
)
def test_rejects_invalid_http_transport(url: str) -> None:
    with pytest.raises(ValueError):
        MCPServerConfig(
            name="remote",
            transport=url,
        )


def test_rejects_unsupported_transport_type() -> None:
    with pytest.raises(TypeError):
        MCPServerConfig(
            name="remote",
            transport=123,  # type: ignore[arg-type]
        )
