import asyncio

from mcp.client.stdio import StdioServerParameters

from agent_runtime.mcp import MCPManager, MCPServerConfig
from agent_runtime.models.contracts import ToolCall
from agent_runtime.security import (
    PermissionEffect,
    PermissionRule,
    RuleBasedPermissionPolicy,
)
from agent_runtime.tools import ToolExecutor, ToolRegistry


async def main() -> None:
    registry = ToolRegistry()
    manager = MCPManager(registry)

    config = MCPServerConfig(
        name="filesystem",
        transport=StdioServerParameters(
            command="npx",
            args=[
                "-y",
                "@modelcontextprotocol/server-filesystem",
                "/tmp",
            ],
        ),
    )

    try:
        registered_tools = await manager.connect_server(config)

        print("Discovered and registered MCP tools:")
        for name in registered_tools:
            print(f"- {name}")

        # Select a known read-only tool rather than assuming the first
        # discovered tool accepts empty arguments.
        selected_tool = "filesystem__list_allowed_directories"

        if selected_tool not in registry:
            raise RuntimeError(
                f"The MCP server did not expose '{selected_tool}'."
            )

        # Demonstrate the normal Tool Engine security path.
        # All tools are denied unless explicitly allowed by this policy.
        policy = RuleBasedPermissionPolicy(
            rules=[
                PermissionRule(
                    policy_id="allow-list-directories",
                    effect=PermissionEffect.ALLOW,
                    tool_names=frozenset({selected_tool}),
                    reason="Allow listing the configured filesystem directories.",
                ),
            ],
        )

        executor = ToolExecutor(
            registry,
            permission_policy=policy,
        )

        result = await executor.execute(
            ToolCall(
                id="mcp-example-001",
                name=selected_tool,
                arguments={},
            )
        )

        print("\nTool execution result:")
        print(f"Tool: {selected_tool}")
        print(f"Success: {result.success}")

        if result.success:
            print(f"Result: {result.result}")
        else:
            print(f"Error: {result.error_message}")

    finally:
        await manager.close()


if __name__ == "__main__":
    asyncio.run(main())