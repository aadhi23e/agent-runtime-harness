"""Public API for MCP integration."""

from agent_runtime.mcp.adapter import MCPManager, MCPToolAdapter
from agent_runtime.mcp.client import MCPClientConnection
from agent_runtime.mcp.contracts import MCPServerConfig
from agent_runtime.mcp.errors import (
    MCPConnectionError,
    MCPError,
    MCPNotConnectedError,
    MCPRemoteToolError,
    MCPToolDiscoveryError,
    MCPToolRegistrationError,
)

__all__ = [
    "MCPClientConnection",
    "MCPConnectionError",
    "MCPError",
    "MCPManager",
    "MCPNotConnectedError",
    "MCPRemoteToolError",
    "MCPServerConfig",
    "MCPToolAdapter",
    "MCPToolDiscoveryError",
    "MCPToolRegistrationError",
]
