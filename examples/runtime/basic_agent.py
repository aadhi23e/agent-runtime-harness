"""Run a basic agent without tools or persistent sessions."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import ModelRegistry, OllamaAdapter
from agent_runtime.models.contracts import GenerationConfig
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


def get_message_text(message: Message | None) -> str:
    """Extract readable text from a message's content parts."""
    if message is None:
        return "(No text message returned.)"

    if isinstance(message.content, str):
        return message.content

    parts = [part.text for part in message.content if hasattr(part, "text")]
    return "\n".join(parts) or "(No text content.)"


async def main() -> None:
    model_registry = ModelRegistry()

    async with OllamaAdapter() as adapter:
        model_registry.register(adapter)

        context_builder = ContextBuilder(
            token_counter=ApproximateTokenCounter(),
        )

        agent = AgentExecutor(
            model_registry=model_registry,
            context_builder=context_builder,
        )

        config = AgentRunConfig(
            provider="ollama",
            model="llama3.2:3b",
            max_steps=3,
            generation=GenerationConfig(
                temperature=0.2,
                max_output_tokens=512,
            ),
        )

        messages = [
            Message(
                role=MessageRole.USER,
                content="Explain how an AI agent runtime works.",
            ),
        ]

        result = await agent.execute(
            config,
            messages,
            system_instructions=(
                "You are a helpful AI engineering assistant. "
                "Explain technical concepts clearly."
            ),
            developer_instructions=("Be accurate and use concise examples."),
        )

        response = result.final_response

        print("Agent response")
        print("=" * 60)
        print(get_message_text(response.message))

        print("\nExecution metadata")
        print("=" * 60)
        print(f"Provider: {response.provider}")
        print(f"Model: {response.model}")
        print(f"Finish reason: {response.finish_reason}")
        print(f"Model steps: {result.model_step_count}")
        print(f"Tool calls executed: {result.tool_calls_executed}")

        if response.usage is not None:
            print(f"Input tokens: {response.usage.input_tokens}")
            print(f"Output tokens: {response.usage.output_tokens}")
            print(f"Total tokens: {response.usage.total_tokens}")


if __name__ == "__main__":
    asyncio.run(main())
