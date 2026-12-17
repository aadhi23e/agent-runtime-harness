
"""Save, retrieve, filter, update, and delete long-term memory records."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agent_runtime.memory import (
    MemoryQuery,
    MemoryRecord,
    SQLiteMemoryStore,
)


async def main() -> None:
    store = SQLiteMemoryStore(
        Path("data") / "long_term_memory_example.sqlite3",
    )
    await store.initialize()

    user_id = "example-user"
    memory_id = str(uuid4())

    # Save a memory record.
    memory = MemoryRecord(
        id=memory_id,
        user_id=user_id,
        content="The user prefers Python examples when learning AI engineering.",
        tags=("preferences", "learning", "python"),
        metadata={
            "source": "example",
            "confidence": 1.0,
        },
    )

    saved = await store.save(memory)

    print("Saved memory")
    print("=" * 60)
    print(f"ID: {saved.id}")
    print(f"Content: {saved.content}")
    print(f"Tags: {saved.tags}")

    # Retrieve a record by ID.
    retrieved = await store.get_memory(memory_id)

    print("\nRetrieved memory")
    print("=" * 60)

    if retrieved is not None:
        print(retrieved.content)
        print(f"Metadata: {retrieved.metadata}")

    # Search using explicit metadata filters.
    query = MemoryQuery(
        user_id=user_id,
        tags=("preferences", "python"),
        limit=10,
    )

    results = await store.search(query)

    print("\nFiltered search results")
    print("=" * 60)

    for record in results:
        print(f"- {record.content}")
        print(f"  Tags: {record.tags}")

    # Update the existing record using the same ID.
    updated = MemoryRecord(
        id=memory_id,
        user_id=user_id,
        content=(
            "The user prefers practical Python examples "
            "and project-based AI engineering learning."
        ),
        tags=("preferences", "learning", "python", "projects"),
        created_at=memory.created_at,
        updated_at=datetime.now(UTC),
        metadata={
            "source": "example",
            "confidence": 1.0,
            "updated": True,
        },
    )

    await store.save(updated)

    print("\nUpdated memory")
    print("=" * 60)

    updated_record = await store.get_memory(memory_id)

    if updated_record is not None:
        print(updated_record.content)
        print(f"Tags: {updated_record.tags}")

    # Demonstrate deletion.
    deleted = await store.delete_memory(memory_id)

    print("\nDeletion")
    print("=" * 60)
    print(f"Deleted: {deleted}")
    print(f"Record after deletion: {await store.get_memory(memory_id)}")


if __name__ == "__main__":
    asyncio.run(main())
