"""Tests for model capabilities."""

import pytest

from agent_runtime.models import ModelCapabilities


def test_model_capabilities_defaults() -> None:
    capabilities = ModelCapabilities()

    assert capabilities.supports_streaming is False
    assert capabilities.supports_tool_calling is False
    assert capabilities.supports_vision is False
    assert capabilities.supports_json_mode is False
    assert capabilities.context_window_tokens is None
    assert capabilities.max_output_tokens is None


def test_model_capabilities_with_supported_features() -> None:
    capabilities = ModelCapabilities(
        supports_streaming=True,
        supports_tool_calling=True,
        supports_vision=True,
        supports_json_mode=True,
        context_window_tokens=8192,
        max_output_tokens=2048,
    )

    assert capabilities.supports_streaming is True
    assert capabilities.supports_tool_calling is True
    assert capabilities.supports_vision is True
    assert capabilities.supports_json_mode is True
    assert capabilities.context_window_tokens == 8192
    assert capabilities.max_output_tokens == 2048


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"context_window_tokens": 0}, "context_window_tokens"),
        ({"context_window_tokens": -1}, "context_window_tokens"),
        ({"max_output_tokens": 0}, "max_output_tokens"),
        ({"max_output_tokens": -1}, "max_output_tokens"),
        (
            {
                "context_window_tokens": 4096,
                "max_output_tokens": 8192,
            },
            "cannot exceed",
        ),
    ],
)
def test_model_capabilities_reject_invalid_values(
    kwargs: dict[str, int],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        ModelCapabilities(**kwargs)


def test_model_capabilities_allow_unknown_limits() -> None:
    capabilities = ModelCapabilities(
        supports_streaming=True,
    )

    assert capabilities.context_window_tokens is None
    assert capabilities.max_output_tokens is None
