"""Share observability across multiple registered model providers."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.models import ModelRegistry, OllamaAdapter
from agent_runtime.observability import (
    InMemoryEventRecorder,
    build_run_summary,
)
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


async def run_with_provider(
    *,
    agent: AgentExecutor,
    recorder: InMemoryEventRecorder,
    provider: str,
    model: str,
) -> None:
    event_count_before = len(recorder.events)

    messages = [
        Message(
            role=MessageRole.USER,
            content=(
                TextContent(
                    text="Give me one practical use of an AI agent."
                ),
            ),
        )
    ]

    result = None
    error = None

    try:
        result = await agent.execute(
            AgentRunConfig(
                provider=provider,
                model=model,
                max_steps=4,
            ),
            messages,
        )
    except Exception as exc:
        error = exc

    # Isolate this run's events from earlier provider runs.
    run_events = recorder.events[event_count_before:]

    run_started = next(
        (
            event
            for event in run_events
            if event.event_type.value == "run_started"
        ),
        None,
    )

    if run_started is None:
        print(f"\nProvider: {provider}")
        print("No run-start event was recorded.")
        if error is not None:
            print(f"Error: {type(error).__name__}: {error}")
        return

    summary = build_run_summary(run_events, run_started.run_id)

    print(f"\nProvider: {provider}")
    print(f"Model: {model}")
    print(f"Status: {summary.status.value}")
    print(f"Model steps: {summary.model_step_count}")
    print(f"Tool calls: {summary.tool_calls_executed}")
    print(f"Successful tool calls: {summary.successful_tool_calls}")
    print(f"Failed tool calls: {summary.failed_tool_calls}")
    print(f"Duration: {summary.duration_ms} ms")

    if result is not None:
        print("Execution completed successfully.")

    if error is not None:
        print(f"Execution error: {type(error).__name__}: {error}")


async def main() -> None:
    registry = ModelRegistry()
    recorder = InMemoryEventRecorder()

    # Register the Ollama provider.
    ollama_adapter = OllamaAdapter()
    registry.register(ollama_adapter)

    # Register additional configured adapters here.
    #
    # For example, once you have constructed your llama.cpp adapter:
    #
    # llama_cpp_adapter = ...
    # registry.register(llama_cpp_adapter)
    #
    # Use the provider ID exposed by that adapter in models_by_provider.

    models_by_provider = {
        "ollama": "llama3.2:3b",
        # "your_provider_id": "your_model_id",
    }

    try:
        if not registry.providers():
            raise RuntimeError(
                "Register at least one model adapter before running."
            )

        agent = AgentExecutor(
            model_registry=registry,
            context_builder=ContextBuilder(ApproximateTokenCounter()),
            event_recorder=recorder,
        )

        for provider in registry.providers():
            model = models_by_provider.get(provider)

            if model is None:
                print(
                    f"Skipping provider '{provider}': "
                    "no model configured in models_by_provider."
                )
                continue

            await run_with_provider(
                agent=agent,
                recorder=recorder,
                provider=provider,
                model=model,
            )

        print("\nTotal recorded events:", len(recorder.events))

    finally:
        await ollama_adapter.aclose()


if __name__ == "__main__":
    asyncio.run(main())