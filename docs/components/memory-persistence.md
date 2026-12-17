# Memory & Persistence

## 1. Overview

The Memory component provides persistent storage for conversation sessions, messages, and long-term memory records.

It allows applications built with Agent Runtime & Harness to preserve conversation history across executions and retrieve previously stored information.

The component is designed around storage protocols, keeping persistence implementations independent of the Agent Runtime and Context Engine.

The initial implementation uses SQLite as its persistence backend.

## 2. Responsibilities

The Memory component is responsible for:

- Managing persistent conversation sessions.
- Storing and retrieving session messages.
- Creating, updating, searching, and deleting memory records.
- Serializing and deserializing persisted data.
- Providing storage interfaces that can support alternative backends.

It does not execute agents, construct model context, or perform model inference.

## 3. Architecture

The Memory component exposes two primary protocols:

### SessionStore

Responsible for conversation session persistence.

Operations:

- `create()` — create a session.
- `get_session()` — retrieve a session by ID.
- `update()` — update session metadata and timestamps.
- `delete_session()` — delete a session and its messages.
- `append_message()` — append a message to a session.
- `list_messages()` — retrieve session messages in chronological order.

### MemoryStore

Responsible for long-term memory record persistence.

Operations:

- `save()` — create or update a memory record.
- `get_memory()` — retrieve a memory record by ID.
- `search()` — retrieve records using explicit query filters.
- `delete_memory()` — delete a memory record.

Both protocols are implemented by `SQLiteMemoryStore`.

## 4. Runtime Integration

The Agent Runtime coordinates session persistence during execution.

A `SessionStore` implementation can be injected into `AgentExecutor`:

```python
executor = AgentExecutor(
    model_registry=model_registry,
    context_builder=context_builder,
    session_store=session_store,
)
```

Session-aware execution uses the optional `session_id` argument:

```python
response = await executor.execute(
    config,
    messages,
    session_id="session-123",
)
```

The supplied messages represent new messages for that execution, not the complete conversation history.

When a session ID is provided, the runtime:

1. Retrieves the existing session.
2. Loads its persisted message history.
3. Appends and persists the newly supplied messages.
4. Builds model context from the combined conversation.
5. Persists assistant tool-call messages and tool results.
6. Persists the final assistant response.

The session must exist before execution. Applications create sessions through `SessionStore.create()`.

When no session ID is supplied, the executor retains its stateless execution behavior.

## 5. Component Boundaries

The Memory component follows clear separation of responsibilities.

| Component | Responsibility |
|---|---|
| Agent Runtime | Coordinates session loading and message persistence |
| Memory | Defines storage protocols and persistence implementations |
| Context Engine | Builds model-ready context |
| Model Layer | Handles model communication and generation |
| Tool Engine | Executes registered tools |

The Context Engine does not access the database directly.

The Runtime coordinates the flow between persistence and context construction.

## 6. SQLite Backend

`SQLiteMemoryStore` provides the initial persistent storage implementation using Python's built-in `sqlite3` module.

The backend stores:

- Sessions
- Session messages
- Long-term memory records

Messages and memory metadata are serialized as JSON.

Session messages are associated with their parent session through a foreign-key relationship with cascading deletion.

The store requires explicit initialization:

```python
store = SQLiteMemoryStore("data/memory.db")
await store.initialize()
```

Database operations use asynchronous wrappers around synchronous SQLite operations.

The initial implementation uses a file-backed database. In-memory SQLite databases are not supported.

## 7. Error Handling

Memory defines a dedicated exception hierarchy:

- `MemoryError`
- `MemoryRecordError`
- `SessionNotFoundError`
- `MemoryNotFoundError`
- `MemoryPersistenceError`
- `MemorySerializationError`

The Agent Runtime exposes runtime-level errors for session integration:

- `AgentSessionNotFoundError`
- `AgentMemoryPersistenceError`

Persistence failures are translated into runtime-level errors when they occur during session loading or message persistence.

## 8. Current Limitations

The initial implementation intentionally focuses on reliable persistence rather than advanced memory intelligence.

Current limitations:

- SQLite is the only provided persistence backend.
- Session creation is handled by the application.
- Session persistence is incremental rather than transactional across an entire agent execution.
- Long-term memory retrieval is not automatically integrated into context construction.
- Semantic memory search and automatic memory extraction are not implemented.
- Advanced conversation summarization and memory consolidation are future capabilities.

## 9. Future Improvements

Potential extensions include:

- Additional storage backends.
- Memory-aware context construction.
- Semantic retrieval and vector-based search.
- Memory extraction and consolidation.
- Conversation summarization.
- Execution recovery and persistence consistency improvements.

These capabilities should build on the existing protocols without coupling storage implementations to the Runtime or Context Engine.