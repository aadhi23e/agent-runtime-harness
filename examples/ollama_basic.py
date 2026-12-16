import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import ModelRegistry, ModelRequest, OllamaAdapter


async def main() -> None:
    async with OllamaAdapter() as adapter:
        registry = ModelRegistry()
        registry.register(adapter)

        model = registry.get("ollama")

        request = ModelRequest(
            model="llama3.2:3b",
            messages=[
                Message(
                    role=MessageRole.USER,
                    content="Explain what an AI agent is in three sentences.",
                )
            ],
        )

        response = await model.generate(request)

        if response.message is not None:
            print(response.message.content[0].text)

        print(f"\nProvider: {response.provider}")
        print(f"Model: {response.model}")
        print(f"Usage: {response.usage}")


# uv run python examples/ollama_basic.py
if __name__ == "__main__":
    asyncio.run(main())
