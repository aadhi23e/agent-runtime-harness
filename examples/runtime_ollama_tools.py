"""Run an Ollama agent with local tool execution."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import OllamaAdapter, ToolDefinition
from agent_runtime.runtime import AgentExecutor, AgentRunConfig
from agent_runtime.tools import ToolExecutor, ToolRegistry


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b


async def main() -> None:
    tool_registry = ToolRegistry()

    tool_registry.register(
        ToolDefinition(
            name="add",
            description="Add two numbers.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        ),
        add,
    )

    tool_registry.register(
        ToolDefinition(
            name="multiply",
            description="Multiply two numbers.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        ),
        multiply,
    )

    async with OllamaAdapter() as adapter:
        from agent_runtime.models import ModelRegistry

        model_registry = ModelRegistry()
        model_registry.register(adapter)

        executor = AgentExecutor(
            model_registry=model_registry,
            context_builder=ContextBuilder(ApproximateTokenCounter()),
            tool_registry=tool_registry,
            tool_executor=ToolExecutor(tool_registry),
        )

        config = AgentRunConfig(
            provider="ollama",
            model="qwen3.5:2b",
            max_steps=8,
        )

        messages = [
            Message(
                role=MessageRole.USER,
                content=(
                    "Calculate (25 + 15) * 3. "
                    "Use the available tools for the calculations "
                    "and explain the result."
                ),
            )
        ]

        print("Running agent...\n")

        response = await executor.execute(
            config,
            messages,
            system_instructions=(
                "You are a helpful assistant. "
                "Use the available tools when calculations are required."
            ),
        )

        if response.message is not None:
            print("Assistant:")
            for part in response.message.content:
                if hasattr(part, "text"):
                    print(part.text, end="", flush=True)
            print("\n")

        print("Finish reason:", response.finish_reason)

        if response.usage is not None:
            print("Usage:", response.usage)

        if response.metrics is not None:
            print("Metrics:", response.metrics)


if __name__ == "__main__":
    asyncio.run(main())
