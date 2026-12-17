"""Run a single Ollama generation through the Agent Runtime."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import ModelRegistry, OllamaAdapter
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


async def main() -> None:
    async with OllamaAdapter() as adapter:
        registry = ModelRegistry()
        registry.register(adapter)

        context_builder = ContextBuilder(
            ApproximateTokenCounter(),
        )

        executor = AgentExecutor(
            model_registry=registry,
            context_builder=context_builder,
        )

        config = AgentRunConfig(
            provider="ollama",
            model="qwen3.5:2b",
        )

        messages = [
            Message(
                role=MessageRole.USER,
                content="Explain how an AI agent works in three sentences.",
            )
        ]

        print("Generating...\n")

        response = await executor.execute(
            config,
            messages,
            system_instructions="You are a helpful AI assistant.",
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

        if response.cost is not None:
            print("Cost:", response.cost)

        if response.tool_calls:
            print("Tool calls returned:", response.tool_calls)


if __name__ == "__main__":
    asyncio.run(main())
