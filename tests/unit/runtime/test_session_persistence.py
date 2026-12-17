"""Tests for Agent Runtime session persistence."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.memory.records import SessionRecord
from agent_runtime.memory.sqlite import SQLiteMemoryStore
from agent_runtime.models import (
    FinishReason,
    ModelRegistry,
    ModelResponse,
)
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import ModelRequest
from agent_runtime.models.streaming import ModelStreamEvent
from agent_runtime.runtime import (
    AgentConfigurationError,
    AgentExecutor,
    AgentMemoryPersistenceError,
    AgentRunConfig,
    AgentSessionNotFoundError,
)


class FakeModelAdapter:
    """Minimal model adapter for session persistence tests."""

    provider = "test-provider"

    def __init__(self, response: ModelResponse) -> None:
        self.response = response
        self.request: ModelRequest | None = None

    async def generate(self, request: ModelRequest) -> ModelResponse:
        self.request = request
        return self.response

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        raise NotImplementedError

    def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]:
        raise NotImplementedError


def make_response(content: str = "Hello!") -> ModelResponse:
    return ModelResponse(
        provider="test-provider",
        model="test-model",
        message=Message(role=MessageRole.ASSISTANT, content=content),
        finish_reason=FinishReason.STOP,
    )


def make_executor(
    adapter: FakeModelAdapter,
    session_store: SQLiteMemoryStore | None = None,
) -> AgentExecutor:
    registry = ModelRegistry()
    registry.register(adapter)

    return AgentExecutor(
        model_registry=registry,
        context_builder=ContextBuilder(ApproximateTokenCounter()),
        session_store=session_store,
    )


async def create_session_store(tmp_path: Path) -> SQLiteMemoryStore:
    store = SQLiteMemoryStore(tmp_path / "memory.db")
    await store.initialize()
    await store.create(SessionRecord(id="session-1"))
    return store


@pytest.mark.asyncio
async def test_session_execution_loads_history_and_persists_new_messages(
    tmp_path: Path,
) -> None:
    store = await create_session_store(tmp_path)

    previous_message = Message(
        role=MessageRole.USER,
        content="My name is Alex.",
    )
    await store.append_message("session-1", previous_message)

    adapter = FakeModelAdapter(make_response("Hello, Alex!"))
    executor = make_executor(adapter, store)

    new_message = Message(
        role=MessageRole.USER,
        content="What is my name?",
    )

    response = await executor.execute(
        AgentRunConfig(
            provider="test-provider",
            model="test-model",
        ),
        [new_message],
        session_id="session-1",
    )

    assert response.message is not None
    assert adapter.request is not None

    request_messages = adapter.request.messages
    assert previous_message in request_messages
    assert new_message in request_messages

    persisted_messages = await store.list_messages("session-1")
    assert persisted_messages == (
        previous_message,
        new_message,
        response.message,
    )


@pytest.mark.asyncio
async def test_session_execution_does_not_duplicate_existing_history(
    tmp_path: Path,
) -> None:
    store = await create_session_store(tmp_path)

    previous_message = Message(
        role=MessageRole.USER,
        content="Earlier conversation.",
    )
    await store.append_message("session-1", previous_message)

    adapter = FakeModelAdapter(make_response())
    executor = make_executor(adapter, store)

    new_message = Message(
        role=MessageRole.USER,
        content="Continue.",
    )

    await executor.execute(
        AgentRunConfig(provider="test-provider", model="test-model"),
        [new_message],
        session_id="session-1",
    )

    assert adapter.request is not None
    assert adapter.request.messages.count(previous_message) == 1
    assert adapter.request.messages.count(new_message) == 1


@pytest.mark.asyncio
async def test_session_execution_requires_configured_store() -> None:
    executor = make_executor(FakeModelAdapter(make_response()))

    with pytest.raises(AgentConfigurationError, match="SessionStore"):
        await executor.execute(
            AgentRunConfig(provider="test-provider", model="test-model"),
            [Message(role=MessageRole.USER, content="Hello.")],
            session_id="session-1",
        )


@pytest.mark.asyncio
async def test_session_execution_rejects_missing_session(
    tmp_path: Path,
) -> None:
    store = SQLiteMemoryStore(tmp_path / "memory.db")
    await store.initialize()

    executor = make_executor(FakeModelAdapter(make_response()), store)

    with pytest.raises(AgentSessionNotFoundError, match="does not exist"):
        await executor.execute(
            AgentRunConfig(provider="test-provider", model="test-model"),
            [Message(role=MessageRole.USER, content="Hello.")],
            session_id="missing-session",
        )


@pytest.mark.asyncio
async def test_session_execution_rejects_empty_session_id(
    tmp_path: Path,
) -> None:
    store = await create_session_store(tmp_path)
    executor = make_executor(FakeModelAdapter(make_response()), store)

    with pytest.raises(AgentConfigurationError, match="session_id"):
        await executor.execute(
            AgentRunConfig(provider="test-provider", model="test-model"),
            [Message(role=MessageRole.USER, content="Hello.")],
            session_id=" ",
        )


@pytest.mark.asyncio
async def test_session_execution_persists_assistant_response(
    tmp_path: Path,
) -> None:
    store = await create_session_store(tmp_path)
    adapter = FakeModelAdapter(make_response("Persisted response."))
    executor = make_executor(adapter, store)

    response = await executor.execute(
        AgentRunConfig(provider="test-provider", model="test-model"),
        [Message(role=MessageRole.USER, content="Hello.")],
        session_id="session-1",
    )

    persisted_messages = await store.list_messages("session-1")

    assert response.message is not None
    assert persisted_messages[-1] == response.message


@pytest.mark.asyncio
async def test_session_execution_preserves_stateless_behavior() -> None:
    adapter = FakeModelAdapter(make_response())
    executor = make_executor(adapter)

    user_message = Message(role=MessageRole.USER, content="Hello.")

    response = await executor.execute(
        AgentRunConfig(provider="test-provider", model="test-model"),
        [user_message],
    )

    assert response.message is not None
    assert adapter.request is not None
    assert adapter.request.messages == (user_message,)


@pytest.mark.asyncio
async def test_session_persistence_failure_is_wrapped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = await create_session_store(tmp_path)

    async def fail_append(session_id: str, message: Message) -> None:
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(store, "append_message", fail_append)

    executor = make_executor(FakeModelAdapter(make_response()), store)

    with pytest.raises(AgentMemoryPersistenceError) as exc_info:
        await executor.execute(
            AgentRunConfig(provider="test-provider", model="test-model"),
            [Message(role=MessageRole.USER, content="Hello.")],
            session_id="session-1",
        )

    assert isinstance(exc_info.value.__cause__, RuntimeError)
