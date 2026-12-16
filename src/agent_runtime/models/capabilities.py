"""Model capability definitions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelCapabilities:
    """Features supported by a model through its provider adapter."""

    supports_streaming: bool = False
    supports_tool_calling: bool = False
    supports_vision: bool = False
    supports_json_mode: bool = False

    supports_reasoning: bool = False
    supports_reasoning_effort: bool = False
    supports_reasoning_summaries: bool = False
    supports_reasoning_events: bool = False

    context_window_tokens: int | None = None
    max_output_tokens: int | None = None

    def __post_init__(self) -> None:
        boolean_fields = (
            "supports_streaming",
            "supports_tool_calling",
            "supports_vision",
            "supports_json_mode",
            "supports_reasoning",
            "supports_reasoning_effort",
            "supports_reasoning_summaries",
            "supports_reasoning_events",
        )

        for name in boolean_fields:
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be a boolean")

        for name in ("context_window_tokens", "max_output_tokens"):
            value = getattr(self, name)

            if value is None:
                continue

            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"{name} must be an integer or None")

            if value <= 0:
                raise ValueError(f"{name} must be positive")

        if (
            self.context_window_tokens is not None
            and self.max_output_tokens is not None
            and self.max_output_tokens > self.context_window_tokens
        ):
            raise ValueError("max_output_tokens cannot exceed context_window_tokens")

        if self.supports_reasoning_effort and not self.supports_reasoning:
            raise ValueError("supports_reasoning_effort requires supports_reasoning")

        if self.supports_reasoning_summaries and not self.supports_reasoning:
            raise ValueError("supports_reasoning_summaries requires supports_reasoning")

        if self.supports_reasoning_events and not self.supports_reasoning:
            raise ValueError("supports_reasoning_events requires supports_reasoning")
