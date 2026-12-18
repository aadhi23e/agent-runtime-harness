# Model Context Protocol (MCP) Integration

The MCP integration connects external Model Context Protocol servers to the SDK's existing Tool Engine.

It allows an application to discover tools exposed by an MCP server, register those tools in the common `ToolRegistry`, and execute them through `ToolExecutor`.

The MCP component is an integration layer. It does not introduce a separate tool execution engine.

## Responsibilities

- Connect to MCP servers over stdio or Streamable HTTP.
- Manage individual server connection lifecycles.
- Discover tools exposed by connected servers.
- Convert MCP tool definitions into the SDK's `ToolDefinition` contract.
- Register remote tools in the existing `ToolRegistry`.
- Forward tool invocations to the corresponding MCP server.
- Normalize remote execution and connection errors.

The MCP component does not implement model inference, agent orchestration, permission policies, or sandboxing. Those responsibilities remain with the existing SDK components.

## Architecture

```text
                         Application
                              |
                              v
                          MCPManager
                              |
                  +-----------+-----------+
                  |                       |
                  v                       v
           MCPClientConnection     MCPClientConnection
                  |                       |
                  v                       v
             MCP Server A             MCP Server B
                  |                       |
                  +-----------+-----------+
                              |
                              v
                        MCPToolAdapter
                              |
                              v
                         ToolRegistry
                              |
                              v
                         ToolExecutor
                              |
                    +---------+---------+
                    |                   |
                    v                   v
              Argument validation   Security policy
                    |                   |
                    +---------+---------+
                              |
                              v
                      Registered callable
                              |
                              v
                       MCP server tool