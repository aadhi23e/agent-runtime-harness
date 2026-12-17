
"""Basic model generation using the Ollama adapter.

Run from the repository root:

    uv run python examples/models/ollama_basic.py

Prerequisites:
    - Ollama must be running.
    - The configured model must be available locally.
"""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    GenerationConfig,
    ModelRegistry,
    ModelRequest,
    OllamaAdapter,
)


MODEL_NAME = "llama3.2:3b"


async def main() -> None:
    """Run a basic Ollama generation request."""

    adapter = OllamaAdapter()

    try:
        registry = ModelRegistry()
        registry.register(adapter)

        model = registry.get("ollama")

        request = ModelRequest(
            model=MODEL_NAME,
            messages=[
                Message(
                    role=MessageRole.SYSTEM,
                    content="You are a concise and helpful assistant.",
                ),
                Message(
                    role=MessageRole.USER,
                    content="Explain what an AI agent runtime does in three sentences.",
                ),
            ],
            generation=GenerationConfig(
                temperature=0.7,
                max_output_tokens=150,
            ),
        )

        response = await model.generate(request)

        print(f"Provider: {response.provider}")
        print(f"Model: {response.model}")
        print(f"Finish reason: {response.finish_reason}")

        if response.message is not None:
            print("\nResponse:")
            for part in response.message.content:
                if hasattr(part, "text"):
                    print(part.text, end="")

            print()

        if response.usage is not None:
            print("\nToken usage:")
            print(f"Input: {response.usage.input_tokens}")
            print(f"Output: {response.usage.output_tokens}")
            print(f"Total: {response.usage.total_tokens}")

        if response.metrics is not None:
            print("\nPerformance:")
            print(f"Total duration: {response.metrics.total_duration}")
            print(
                "Tokens per second: "
                f"{response.metrics.output_tokens_per_second}"
            )

    finally:
        await adapter.aclose()


if __name__ == "__main__":
    asyncio.run(main())
