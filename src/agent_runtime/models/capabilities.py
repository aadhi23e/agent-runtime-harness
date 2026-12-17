"""Model capability definitions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelCapabilities:
    """Features supported by a model through its provider adapter."""

    """Describe the capabilities and limits of a model."""

    # Whether the model adapter supports streaming responses.
    # If False, responses may only be available after generation completes.
    supports_streaming: bool = False

    # Whether the model can generate structured tool calls.
    # This does not mean the SDK executes those tools.
    supports_tool_calling: bool = False

    # Whether the model can accept and process image inputs.
    supports_vision: bool = False

    # Whether the model supports constrained JSON output.
    # For example, requesting a response that follows a JSON schema.
    supports_json_mode: bool = False

    # Whether the model supports a reasoning mode or reasoning-related output.
    # This does not grant access to private chain-of-thought.
    supports_reasoning: bool = False

    # Whether the model allows the application to configure reasoning effort.
    # For example: low, medium, or high.
    supports_reasoning_effort: bool = False

    # Whether the provider can return explicit, safe reasoning summaries.
    # These are summaries, not raw private reasoning.
    supports_reasoning_summaries: bool = False

    # Whether the adapter can detect reasoning lifecycle events.
    # For example: reasoning started and reasoning ended.
    supports_reasoning_events: bool = False

    # Maximum number of input tokens supported by the model's context window.
    # None means the limit is unknown or unavailable.
    context_window_tokens: int | None = None

    # Maximum number of output tokens the model can generate.
    # None means the limit is unknown or unavailable.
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
