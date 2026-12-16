"""Basic llama.cpp adapter example."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import LlamaCppAdapter, ModelRequest


async def main() -> None:
    async with LlamaCppAdapter(
        base_url="http://localhost:8080",
    ) as adapter:
        capabilities = await adapter.get_capabilities("local-model")

        print("Provider:", adapter.provider)
        print("Capabilities:", capabilities)

        request = ModelRequest(
            model="local-model",
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="Explain what an AI agent is in three sentences.",
                )
            ],
        )

        response = await adapter.generate(request)

        if response.message is not None:
            print("\nResponse:")
            for part in response.message.content:
                print(part.text)

        print("\nModel:", response.model)
        print("Finish reason:", response.finish_reason)
        print("Usage:", response.usage)


if __name__ == "__main__":
    asyncio.run(main())
