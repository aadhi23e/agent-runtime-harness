
"""Create a session and persist/retrieve its conversation messages."""

import asyncio
from pathlib import Path
from uuid import uuid4

from agent_runtime.context import Message, MessageRole
from agent_runtime.memory import (
    SQLiteMemoryStore,
    SessionRecord,
)


async def main() -> None:
    store = SQLiteMemoryStore(
        Path("data") / "session_example.sqlite3",
    )
    await store.initialize()

    session_id = str(uuid4())

    # Create a persistent session.
    session = SessionRecord(
        id=session_id,
        user_id="example-user",
        metadata={"purpose": "session-persistence-example"},
    )

    await store.create(session)

    # Persist conversation messages.
    messages = [
        Message(
            role=MessageRole.USER,
            content="What is an AI agent runtime?",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="It manages the execution of AI agents.",
        ),
        Message(
            role=MessageRole.USER,
            content="What responsibilities does it handle?",
        ),
    ]

    for message in messages:
        await store.append_message(session_id, message)

    # Retrieve session metadata and conversation history.
    retrieved_session = await store.get_session(session_id)
    history = await store.list_messages(session_id)

    print("Session")
    print("=" * 60)
    print(f"ID: {retrieved_session.id if retrieved_session else None}")
    print(f"User: {retrieved_session.user_id if retrieved_session else None}")
    print(f"Metadata: {retrieved_session.metadata if retrieved_session else None}")

    print("\nPersisted conversation")
    print("=" * 60)

    for index, message in enumerate(history, start=1):
        if isinstance(message.content, str):
            content = message.content
        else:
            content = "\n".join(
                part.text
                for part in message.content
                if hasattr(part, "text")
            )

        print(f"{index}. [{message.role.value}] {content}")

    print(f"\nTotal persisted messages: {len(history)}")


if __name__ == "__main__":
    asyncio.run(main())
