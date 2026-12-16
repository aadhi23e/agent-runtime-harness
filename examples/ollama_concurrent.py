import asyncio
from time import perf_counter

from agent_runtime.context import Message, MessageRole
from agent_runtime.models import ModelRequest, OllamaAdapter


async def send_request(
    adapter: OllamaAdapter,
    session_id: str,
    prompt: str,
) -> None:
    """Send an independent request through the shared adapter."""

    request = ModelRequest(
        model="llama3.2:3b",
        messages=[
            Message(
                role=MessageRole.USER,
                content=prompt,
            )
        ],
    )

    started = perf_counter()

    response = await adapter.generate(request)

    elapsed = perf_counter() - started

    print(f"\nSession: {session_id}")
    print(f"Response: {response.message}")
    print(f"Duration: {elapsed:.2f}s")


async def main() -> None:
    async with OllamaAdapter() as adapter:
        tasks = [
            send_request(
                adapter,
                "session-001",
                "Explain Python in three sentences.",
            ),
            send_request(
                adapter,
                "session-002",
                "Explain FastAPI in three sentences.",
            ),
            send_request(
                adapter,
                "session-003",
                "Explain asynchronous programming in three sentences.",
            ),
        ]

        started = perf_counter()

        await asyncio.gather(*tasks)

        total_elapsed = perf_counter() - started

        print("\n------------------------------")
        print(f"Total elapsed: {total_elapsed:.2f}s")
        print("All requests completed.")
        print("------------------------------")


# uv run python examples/ollama_concurrent.py
if __name__ == "__main__":
    asyncio.run(main())
