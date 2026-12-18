"""Exceptions raised by the MCP integration."""


class MCPError(Exception):
    """Base exception for MCP integration errors."""


class MCPConnectionError(MCPError):
    """Raised when an MCP connection cannot be established."""


class MCPNotConnectedError(MCPError):
    """Raised when an operation requires an active connection."""


class MCPToolDiscoveryError(MCPError):
    """Raised when MCP tools cannot be discovered or converted."""


class MCPToolRegistrationError(MCPError):
    """Raised when MCP tools cannot be registered."""


class MCPRemoteToolError(MCPError):
    """Raised when an MCP server reports a remote tool execution error."""
