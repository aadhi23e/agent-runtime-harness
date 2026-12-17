"""Tests for memory storage protocols."""

from agent_runtime.memory import MemoryStore, SessionStore


def test_session_store_defines_expected_operations() -> None:
    expected = (
        "create",
        "get_session",
        "update",
        "delete_session",
        "append_message",
        "list_messages",
    )

    for method in expected:
        assert hasattr(SessionStore, method)


def test_memory_store_defines_expected_operations() -> None:
    expected = (
        "save",
        "get_memory",
        "search",
        "delete_memory",
    )

    for method in expected:
        assert hasattr(MemoryStore, method)
