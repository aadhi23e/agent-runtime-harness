"""Tests for Memory storage protocol definitions."""

from agent_runtime.memory import MemoryStore, SessionStore


def test_session_store_defines_expected_operations() -> None:
    expected = (
        "create",
        "get",
        "update",
        "delete",
        "append_message",
        "list_messages",
    )

    for method in expected:
        assert hasattr(SessionStore, method)


def test_memory_store_defines_expected_operations() -> None:
    expected = ("save", "get", "search", "delete")

    for method in expected:
        assert hasattr(MemoryStore, method)
