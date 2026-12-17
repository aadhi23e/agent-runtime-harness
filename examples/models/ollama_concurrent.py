
"""Concurrent model generation using the Ollama adapter.

Run from the repository root:

    uv run python examples/models/ollama_concurrent.py

Prerequisites:
    - Ollama must be running.
    - The configured model must be available locally.
"""

import asyncio
from time import perf_counter

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    GenerationConfig,
    ModelRegistry,
    ModelRequest,
    OllamaAdapter,
)


MODEL_NAME = "llama3.2:3b"

PROMPTS = [
    "Explain the purpose of a context engine in an AI agent SDK.",
    "What is the difference between an LLM and an AI agent?",
    "Explain why tool execution should be separated from model communication.",
]


def build_request(prompt: str) -> ModelRequest:
    """Build an independent model request."""

    return ModelRequest(
        model=MODEL_NAME,
        messages=[
            Message(
                role=MessageRole.SYSTEM,
                content="You are a concise technical assistant. Keep answers brief.",
            ),
            Message(
                role=MessageRole.USER,
                content=prompt,
            ),
        ],
        generation=GenerationConfig(
            temperature=0.5,
            max_output_tokens=120,
        ),
    )


async def generate_one(
    adapter: OllamaAdapter,
    request: ModelRequest,
    request_number: int,
) -> None:
    """Execute and display one model request."""

    started_at = perf_counter()

    response = await adapter.generate(request)

    elapsed = perf_counter() - started_at

    print(f"\n{'=' * 60}")
    print(f"Request {request_number}")
    print(f"{'=' * 60}")
    print(f"Provider: {response.provider}")
    print(f"Model: {response.model}")
    print(f"Elapsed time: {elapsed:.2f}s")

    if response.message is not None:
        print("\nResponse:")
        for part in response.message.content:
            if hasattr(part, "text"):
                print(part.text, end="")
        print()

    if response.usage is not None:
        print(
            f"Tokens: input={response.usage.input_tokens}, "
            f"output={response.usage.output_tokens}"
        )


async def main() -> None:
    """Execute multiple independent requests concurrently."""

    adapter = OllamaAdapter()
    registry = ModelRegistry()

    try:
        registry.register(adapter)
        model = registry.get("ollama")

        requests = [
            build_request(prompt)
            for prompt in PROMPTS
        ]

        print(f"Provider: {model.provider}")
        print(f"Model: {MODEL_NAME}")
        print(f"Concurrent requests: {len(requests)}")

        started_at = perf_counter()

        await asyncio.gather(
            *[
                generate_one(adapter, request, index)
                for index, request in enumerate(requests, start=1)
            ]
        )

        total_elapsed = perf_counter() - started_at

        print(f"\n{'=' * 60}")
        print(f"All requests completed in {total_elapsed:.2f}s")
        print(f"{'=' * 60}")

    finally:
        await adapter.aclose()


if __name__ == "__main__":
    asyncio.run(main())
