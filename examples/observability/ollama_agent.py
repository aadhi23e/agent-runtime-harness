"""Integrate observability with an Ollama-backed agent."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
    TextContent,
)
from agent_runtime.models import ModelRegistry
from agent_runtime.models.adapters.ollama import OllamaAdapter
from agent_runtime.observability import (
    EventType,
    InMemoryEventRecorder,
    build_run_summary,
)
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


async def main() -> None:
    adapter = OllamaAdapter(
        base_url="http://localhost:11434",
        timeout=120.0,
    )

    registry = ModelRegistry()
    registry.register(adapter)

    recorder = InMemoryEventRecorder()

    agent = AgentExecutor(
        model_registry=registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        event_recorder=recorder,
    )

    messages = [
        Message(
            role=MessageRole.USER,
            content=(TextContent(text="Explain what an AI agent runtime does."),),
        )
    ]

    config = AgentRunConfig(
        provider="ollama",
        model="llama3.2:3b",
        max_steps=4,
    )

    try:
        result = await agent.execute(config, messages)

        print("Assistant response:")
        if result.final_response.message is not None:
            for content in result.final_response.message.content:
                if isinstance(content, TextContent):
                    print(content.text)

        print("\nRecorded lifecycle events:")
        for event in recorder.events:
            print(f"- {event.event_type.value}")

        run_started = next(
            event
            for event in recorder.events
            if event.event_type is EventType.RUN_STARTED
        )

        summary = build_run_summary(recorder.events, run_started.run_id)

        print("\nRun summary:")
        print(f"Status: {summary.status.value}")
        print(f"Model steps: {summary.model_step_count}")
        print(f"Tool calls: {summary.tool_calls_executed}")
        print(f"Duration: {summary.duration_ms} ms")

    finally:
        await adapter.aclose()


if __name__ == "__main__":
    asyncio.run(main())
