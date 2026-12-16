"""Stream an Ollama response using normalized SDK events."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    ModelRequest,
    OllamaAdapter,
    ReasoningConfig,
    StreamEventType,
)


async def main() -> None:
    async with OllamaAdapter() as adapter:
        request = ModelRequest(
            model="qwen3.5:2b",
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="Explain how an AI agent works in three sentences.",
                )
            ],
            reasoning=ReasoningConfig(
                enabled=True,
            ),
        )

        assistant_started = False

        async for event in adapter.stream(request):
            if event.type == StreamEventType.MESSAGE_START:
                print("Thinking...", end="", flush=True)

            elif event.type == StreamEventType.REASONING_STARTED:
                # The provider has indicated that its reasoning phase started.
                pass

            elif event.type == StreamEventType.REASONING_ENDED:
                print("\n")

            elif event.type == StreamEventType.REASONING_SUMMARY_DELTA:
                print(
                    f"\nReasoning summary: {event.reasoning_summary}",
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
                    event.tool_name,
                    event.tool_arguments_delta,
                    flush=True,
                )

            elif event.type == StreamEventType.TOOL_CALL_COMPLETE:
                print(
                    "\nTool call complete:",
                    event.tool_call,
                    flush=True,
                )

            elif event.type == StreamEventType.USAGE:
                print("\n\nUsage:", event.usage)

            elif event.type == StreamEventType.METRICS:
                print("Metrics:", event.metrics)

            elif event.type == StreamEventType.COST:
                print("Cost:", event.cost)

            elif event.type == StreamEventType.MESSAGE_END:
                print("\nFinished:", event.finish_reason)


if __name__ == "__main__":
    asyncio.run(main())
