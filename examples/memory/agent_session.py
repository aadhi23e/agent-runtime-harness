
"""Continue an agent conversation across separate executions."""

import asyncio
from pathlib import Path
from uuid import uuid4

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.memory import SQLiteMemoryStore, SessionRecord
from agent_runtime.models import ModelRegistry, OllamaAdapter
from agent_runtime.models.contracts import GenerationConfig
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


def get_message_text(message: Message | None) -> str:
    """Extract readable text from a message."""
    if message is None:
        return "(No text message returned.)"

    if isinstance(message.content, str):
        return message.content

    parts = [
        part.text
        for part in message.content
        if hasattr(part, "text")
    ]
    return "\n".join(parts) or "(No text content.)"


async def main() -> None:
    # 1. Initialize persistent storage.
    store = SQLiteMemoryStore(
        Path("data") / "agent_sessions.sqlite3",
    )
    await store.initialize()

    # 2. Create a session before executing the agent.
    session_id = str(uuid4())

    await store.create(
        SessionRecord(
            id=session_id,
            user_id="example-user",
            metadata={"example": "agent-session"},
        )
    )

    # 3. Configure the model.
    model_registry = ModelRegistry()

    async with OllamaAdapter() as adapter:
        model_registry.register(adapter)

        # 4. Configure context management.
        context_builder = ContextBuilder(
            token_counter=ApproximateTokenCounter(),
        )

        # 5. Connect the session store to the runtime.
        agent = AgentExecutor(
            model_registry=model_registry,
            context_builder=context_builder,
            session_store=store,
        )

        config = AgentRunConfig(
            provider="ollama",
            model="llama3.2:3b",
            max_steps=4,
            generation=GenerationConfig(
                temperature=0.2,
                max_output_tokens=256,
            ),
        )

        instructions = (
            "You are a helpful AI engineering assistant. "
            "Use the conversation history to answer follow-up questions."
        )

        # 6. First execution: introduce a project.
        print("Execution 1")
        print("=" * 60)

        first_response = await agent.execute(
            config,
            [
                Message(
                    role=MessageRole.USER,
                    content=(
                        "I am building a Python SDK called Agent Runtime. "
                        "Its main components include Context, Models, "
                        "Tools, Runtime, and Memory."
                    ),
                ),
            ],
            system_instructions=instructions,
            session_id=session_id,
        )

        print(get_message_text(first_response.message))

        # 7. Second execution: send only a new message.
        # The runtime automatically loads the existing session history.
        print("\nExecution 2")
        print("=" * 60)

        second_response = await agent.execute(
            config,
            [
                Message(
                    role=MessageRole.USER,
                    content=(
                        "What are the main components of my SDK?"
                    ),
                ),
            ],
            system_instructions=instructions,
            session_id=session_id,
        )

        print(get_message_text(second_response.message))

    # 8. Inspect the persisted conversation.
    history = await store.list_messages(session_id)

    print("\nPersisted session history")
    print("=" * 60)

    for index, message in enumerate(history, start=1):
        print(f"\n{index}. [{message.role.value}]")
        print(get_message_text(message))

    print(f"\nTotal persisted messages: {len(history)}")


if __name__ == "__main__":
    asyncio.run(main())
