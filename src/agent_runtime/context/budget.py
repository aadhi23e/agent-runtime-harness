"""Context token budget configuration."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ContextBudget:
    """Token limits for constructing model input context."""

    max_context_tokens: int
    reserved_output_tokens: int = 0
    safety_margin_tokens: int = 0

    def __post_init__(self) -> None:
        if self.max_context_tokens <= 0:
            raise ValueError("max_context_tokens must be greater than zero.")

        if self.reserved_output_tokens < 0:
            raise ValueError("reserved_output_tokens cannot be negative.")

        if self.safety_margin_tokens < 0:
            raise ValueError("safety_margin_tokens cannot be negative.")

        if self.input_token_limit <= 0:
            raise ValueError(
                "Output reserve and safety margin must leave "
                "a positive input token budget."
            )

    @property
    def input_token_limit(self) -> int:
        """Maximum tokens available for input context."""

        return (
            self.max_context_tokens
            - self.reserved_output_tokens
            - self.safety_margin_tokens
        )
