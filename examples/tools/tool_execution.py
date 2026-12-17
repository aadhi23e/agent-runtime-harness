"""Example of executing synchronous and asynchronous tools."""

import asyncio

from agent_runtime.models import ToolCall, ToolDefinition
from agent_runtime.tools import ToolExecutor, ToolRegistry


def search_web(query: str) -> str:
    return f"Found results for: {query}"


async def get_details(topic: str) -> dict[str, str]:
    return {
        "topic": topic,
        "status": "completed",
    }


async def main() -> None:
    registry = ToolRegistry()

    registry.register(
        definition=ToolDefinition(
            name="search_web",
            description="Search the web.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        ),
        function=search_web,
    )

    registry.register(
        definition=ToolDefinition(
            name="get_details",
            description="Get additional information.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                },
                "required": ["topic"],
            },
        ),
        function=get_details,
    )

    executor = ToolExecutor(registry)

    calls = [
        ToolCall(
            id="call_001",
            name="search_web",
            arguments={"query": "AI agents"},
        ),
        ToolCall(
            id="call_002",
            name="get_details",
            arguments={"topic": "Agent Runtime"},
        ),
    ]

    for call in calls:
        result = await executor.execute(call)

        print(f"\nTool: {result.tool_name}")
        print(f"Success: {result.success}")
        print(f"Result: {result.result}")
        print(f"Duration: {result.duration_ms:.2f} ms")


if __name__ == "__main__":
    asyncio.run(main())
