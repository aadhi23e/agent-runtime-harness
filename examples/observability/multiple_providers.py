"""Share observability across multiple registered model providers."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.models import ModelRegistry
from agent_runtime.observability import (
    InMemoryEventRecorder,
    build_run_summary,
)
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


async def run_with_provider(
    *,
    registry: ModelRegistry,
    provider: str,
    model: str,
) -> None:
    recorder = InMemoryEventRecorder()

    agent = AgentExecutor(
        model_registry=registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        event_recorder=recorder,
    )

    messages = [
        Message(
            role=MessageRole.USER,
            content=(TextContent(text="Give me one practical use of an AI agent."),),
        )
    ]

    result = await agent.execute(
        AgentRunConfig(
            provider=provider,
            model=model,
            max_steps=4,
        ),
        messages,
    )

    run_started = next(
        event for event in recorder.events if event.event_type.value == "run_started"
    )
    summary = build_run_summary(recorder.events, run_started.run_id)

    print(f"\nProvider: {provider}")
    print(f"Model: {model}")
    print(f"Status: {summary.status.value}")
    print(f"Model steps: {result.model_step_count}")
    print(f"Duration: {summary.duration_ms} ms")


async def main() -> None:
    registry = ModelRegistry()

    # Register adapters configured for your environment:
    #
    # registry.register(ollama_adapter)
    # registry.register(llama_cpp_adapter)
    #
    # Then invoke the same runtime with the corresponding provider IDs:
    #
    # await run_with_provider(
    #     registry=registry,
    #     provider="ollama",
    #     model="llama3.2:3b",
    # )
    #
    # await run_with_provider(
    #     registry=registry,
    #     provider="llama_cpp",
    #     model="your-model",
    # )

    if not registry.providers():
        raise RuntimeError(
            "Register at least one configured model adapter before running."
        )


if __name__ == "__main__":
    asyncio.run(main())
