"""Stream a response from Ollama using normalized SDK events."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import (
    ModelRequest,
    OllamaAdapter,
    StreamEventType,
)


async def main() -> None:
    async with OllamaAdapter() as adapter:
        request = ModelRequest(
            model="llama3.2:3b",
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="Explain how an AI agent works in three sentences.",
                )
            ],
        )

        async for event in adapter.stream(request):
            if event.type == StreamEventType.MESSAGE_START:
                print("Assistant: ", end="", flush=True)

            elif event.type == StreamEventType.TEXT_DELTA:
                print(event.text, end="", flush=True)

            elif event.type == StreamEventType.TOOL_CALL_COMPLETE:
                print("\nTool call:", event.tool_call)

            elif event.type == StreamEventType.USAGE:
                print("\nUsage:", event.usage)

            elif event.type == StreamEventType.MESSAGE_END:
                print("\nFinished:", event.finish_reason)


if __name__ == "__main__":
    asyncio.run(main())
