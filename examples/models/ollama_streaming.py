
"""Streaming model generation using normalized Ollama events.

Run from the repository root:

    uv run python examples/models/ollama_streaming.py

Prerequisites:
    - Ollama must be running.
    - The configured model must be available locally.
"""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    ModelRequest,
    OllamaAdapter,
    ReasoningConfig,
    StreamEventType,
)


MODEL_NAME = "qwen3.5:2b"


async def main() -> None:
    """Stream a model response and handle normalized SDK events."""

    async with OllamaAdapter() as adapter:
        request = ModelRequest(
            model=MODEL_NAME,
            messages=[
                Message(
                    role=MessageRole.SYSTEM,
                    content="You are a concise and helpful technical assistant.",
                ),
                Message(
                    role=MessageRole.USER,
                    content="Explain how an AI agent works in three sentences.",
                ),
            ],
            reasoning=ReasoningConfig(
                enabled=True,
            ),
        )

        assistant_started = False

        print(f"Provider: {adapter.provider}")
        print(f"Model: {MODEL_NAME}\n")

        async for event in adapter.stream(request):

            if event.type == StreamEventType.MESSAGE_START:
                print("Generation started.\n")

            elif event.type == StreamEventType.REASONING_STARTED:
                print("Reasoning phase started.")

            elif event.type == StreamEventType.REASONING_ENDED:
                print("Reasoning phase ended.\n")

            elif event.type == StreamEventType.REASONING_SUMMARY_DELTA:
                print(
                    f"Reasoning summary: {event.reasoning_summary}",
                    flush=True,
                )

            elif event.type == StreamEventType.TEXT_DELTA:
                if not assistant_started:
                    print("Assistant: ", end="", flush=True)
                    assistant_started = True

                print(event.text, end="", flush=True)

            elif event.type == StreamEventType.TOOL_CALL_DELTA:
                print(
                    "\nTool call update:",
                    f"index={event.tool_call_index}",
                    f"name={event.tool_name}",
                    f"arguments={event.tool_arguments_delta}",
                    flush=True,
                )

            elif event.type == StreamEventType.TOOL_CALL_COMPLETE:
                print(f"\nTool call completed: {event.tool_call}")

            elif event.type == StreamEventType.USAGE:
                print(f"\n\nToken usage: {event.usage}")

            elif event.type == StreamEventType.METRICS:
                print(f"Performance metrics: {event.metrics}")

            elif event.type == StreamEventType.COST:
                print(f"Generation cost: {event.cost}")

            elif event.type == StreamEventType.MESSAGE_END:
                print(f"\nGeneration finished: {event.finish_reason}")


if __name__ == "__main__":
    asyncio.run(main())
