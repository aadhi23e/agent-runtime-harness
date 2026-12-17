# Memory & Persistence

The Memory component provides persistent storage for conversation sessions, session messages, and long-term memory records.

It allows applications built with Agent Runtime & Harness to preserve conversation history across executions and retrieve previously stored information.

The component is based on storage protocols so persistence implementations can be replaced without coupling storage details to the Agent Runtime or Context Engine.

The initial implementation uses SQLite.

## Responsibilities

The Memory component is responsible for:

- Creating, retrieving, updating, and deleting sessions.
- Storing and retrieving session messages.
- Creating, retrieving, searching, and deleting memory records.
- Serializing and deserializing persisted data.
- Providing storage protocols for alternative backends.

It does not execute agents, construct model context, or perform model inference.

## Storage protocols

The component exposes two primary protocols.

### SessionStore

Responsible for conversation session persistence.

| Operation | Purpose |
|---|---|
| `create()` | Create a session |
| `get_session()` | Retrieve a session by ID |
| `update()` | Update a session |
| `delete_session()` | Delete a session and its messages |
| `append_message()` | Append a message to a session |
| `list_messages()` | Retrieve session messages in chronological order |

### MemoryStore

Responsible for long-term memory record persistence.

| Operation | Purpose |
|---|---|
| `save()` | Create or update a memory record |
| `get_memory()` | Retrieve a memory record by ID |
| `search()` | Retrieve records using explicit query filters |
| `delete_memory()` | Delete a memory record |

`SQLiteMemoryStore` implements both protocols.

## Runtime integration

The Agent Runtime can use an injected `SessionStore` to load and persist conversation history.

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

The current runtime integration uses `SessionStore`. Long-term `MemoryStore` retrieval is not automatically injected into runtime context.

## SQLite backend

`SQLiteMemoryStore` provides the initial persistence implementation using Python's built-in `sqlite3` module.

It stores:

- Session records.
- Session messages.
- Long-term memory records.

Structured message content, tool calls, metadata, and tags are serialized as JSON.

Session messages are associated with their parent session through a foreign-key relationship with cascading deletion.

The store requires explicit initialization:

```python
store = SQLiteMemoryStore("data/memory.db")
await store.initialize()
```

Database operations use asynchronous wrappers around synchronous SQLite operations.

The initial implementation requires a file-backed database. In-memory SQLite databases are not supported.

## Error handling

The Memory component defines persistence-related errors, including:

- `MemoryPersistenceError`
- `MemorySerializationError`
- `SessionNotFoundError`

The Agent Runtime exposes runtime-level errors for session integration:

- `AgentSessionNotFoundError`
- `AgentMemoryPersistenceError`

Persistence failures are translated into runtime-level errors when they occur during session loading or message persistence.

## Component boundaries

| Component | Responsibility |
|---|---|
| Agent Runtime | Coordinates session loading and message persistence |
| Memory | Defines storage protocols and persistence implementations |
| Context Engine | Builds model-ready context |
| Model Layer | Handles model communication and generation |
| Tool Engine | Executes registered tools |

The Context Engine does not access the database directly. The Runtime coordinates the flow between persistence and context construction.

## Current limitations

- SQLite is the only provided persistence backend.
- Session creation is handled by the application.
- Session persistence is incremental rather than transactional across an entire agent execution.
- Long-term memory retrieval is not automatically integrated into context construction.
- Semantic memory search, automatic memory extraction, and memory consolidation are not implemented.
- Advanced conversation summarization and execution recovery are not implemented.

## Future improvements

Potential extensions include additional storage backends, memory-aware context construction, semantic retrieval, memory extraction and consolidation, conversation summarization, and stronger execution recovery.

These capabilities should build on the existing protocols without coupling storage implementations to the Runtime or Context Engine.
